import json
import os
import re
import threading
from dataclasses import dataclass
from pathlib import Path

import anthropic
import duckdb
import pandas as pd

from persuadables import decisao, relatorio

OPENROUTER = os.environ.get("OPENROUTER_API_KEY")
MODELO = os.environ.get(
    "PERSUADABLES_MODELO", "anthropic/claude-opus-5.5" if OPENROUTER else "claude-opus-5-5"
)
REPORTS = Path(__file__).resolve().parents[2] / "reports"
MAX_VOLTAS = 8
MAX_LINHAS = 50
TENTATIVAS = 8
TOLERANCIA = 0.01
DOLARES_POR_MILHAO = {"entrada": 4.0, "saida": 20.0}
MEMORIA_DA_CONSULTA = "1GB"
THREADS_DA_CONSULTA = 2
SEGUNDOS_POR_CONSULTA = 10
RESPOSTA_FINAL = re.compile(r"^RESPOSTA:\s*(-?\d+(?:\.\d+)?)\s*$", re.MULTILINE)
TABELAS = {
    "efeito": "20_placar_experimento/03_efeito.csv",
    "segmentos": "20_placar_experimento/05_segmentos_bh.csv",
    "cuped": "20_placar_experimento/04_cuped.csv",
    "modelos": "40_uplift/metricas.csv",
    "influenciados": "40_uplift/quem_e_influenciado.csv",
    "curvas": "50_decisao/curvas.csv",
}
COLUNAS_DO_LUCRO = [
    "contatos",
    "incrementais",
    "inf",
    "sup",
    "ticket",
    "custo",
    "lucro",
    "lucro_inf",
    "lucro_sup",
    "lucro_validacao",
    "lucro_vs_todos",
    "lucro_vs_todos_inf",
    "lucro_vs_todos_sup",
]
SISTEMA = (
    "Você é analista de CRM e responde perguntas sobre o experimento nos relatórios carregados. "
    "Use as ferramentas: `consultar` lê as tabelas de "
    "resultado e `lucro` calcula compradores e lucro de um orçamento. Para escolher a fração "
    "de envio por uplift, use `comparar_orcamentos` uma vez com o custo e a margem da pergunta. "
    "Valores em rublos, "
    "efeitos em pontos percentuais. Termine sempre com uma linha 'RESPOSTA: <número>', sem "
    "separador de milhar e com ponto como separador decimal."
)


@dataclass(frozen=True)
class Resposta:
    texto: str
    valor: float | None
    stop_reason: str
    tokens_entrada: int
    tokens_saida: int


def ferramenta(nome: str, descricao: str, **campos: dict) -> dict:
    return {
        "name": nome,
        "description": descricao,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": campos,
            "required": list(campos),
            "additionalProperties": False,
        },
    }


def ferramentas(reports: Path = REPORTS) -> list[dict]:
    tabelas = "; ".join(
        f"{nome}({', '.join(pd.read_csv(reports / arquivo, nrows=0).columns)})"
        for nome, arquivo in TABELAS.items()
    )
    numero = {"type": "number"}
    return [
        ferramenta(
            "consultar",
            f"Executa um SELECT (DuckDB) nas tabelas: {tabelas}.",
            sql={"type": "string"},
        ),
        ferramenta(
            "lucro",
            "Compradores incrementais e lucro de mandar a campanha para uma fração da base, "
            "ordenada por uma estratégia. Frações de 0.05 a 1.0, de 0.05 em 0.05. "
            "`lucro_validacao` é o lucro no conjunto de validação: a fração recomendada é a de "
            "maior `lucro_validacao`. `lucro_vs_todos` é a diferença para mandar para todos.",
            estrategia={"type": "string", "enum": ["aleatório", "propensão", "uplift"]},
            fracao=numero,
            custo_por_contato=numero,
            margem=numero,
        ),
        ferramenta(
            "comparar_orcamentos",
            "Compara todas as frações de envio por uplift em uma chamada e retorna a porcentagem "
            "da base com maior lucro na validação. Informe a margem como fração (20% = 0.2).",
            custo_por_contato=numero,
            margem=numero,
        ),
    ]


def consultar(sql: str, reports: Path = REPORTS) -> str:
    comando = sql.strip().rstrip(";")
    if not re.match(r"(SELECT|WITH)\b", comando, re.IGNORECASE) or ";" in comando:
        return "erro: só um SELECT por vez"
    with duckdb.connect() as con:
        for nome, arquivo in TABELAS.items():
            con.execute(f"CREATE TABLE {nome} AS SELECT * FROM '{(reports / arquivo).as_posix()}'")
        con.execute(f"SET memory_limit = '{MEMORIA_DA_CONSULTA}'")
        con.execute(f"SET threads = {THREADS_DA_CONSULTA}")
        con.execute("SET enable_external_access = false")
        con.execute("SET lock_configuration = true")
        limite_de_tempo = threading.Timer(SEGUNDOS_POR_CONSULTA, con.interrupt)
        limite_de_tempo.start()
        try:
            linhas = con.execute(comando).df().head(MAX_LINHAS)
        except duckdb.Error as erro:
            return f"erro: {erro}"
        finally:
            limite_de_tempo.cancel()
    return linhas.to_json(orient="records", force_ascii=False)


def lucro(
    estrategia: str, fracao: float, custo_por_contato: float, margem: float, reports: Path = REPORTS
) -> dict:
    curvas = pd.read_csv(reports / "50_decisao" / "curvas.csv")
    premissas = json.loads((reports / "50_decisao" / "premissas.json").read_text(encoding="utf-8"))
    no_orcamento = (curvas["estrategia"] == estrategia) & (
        curvas["fracao"].round(2) == round(fracao, 2)
    )
    if not no_orcamento.any():
        return {"erro": "fração fora da grade de 0.05 a 1.0"}
    linha = decisao.financeiro(
        curvas[no_orcamento], premissas["n_base"], decisao.Premissas(custo_por_contato, margem)
    )
    return {coluna: round(float(linha[coluna].iloc[0]), 2) for coluna in COLUNAS_DO_LUCRO}


def executar(nome: str, entrada: dict, reports: Path = REPORTS) -> str:
    despacho = {
        "consultar": lambda: consultar(entrada["sql"], reports),
        "lucro": lambda: json.dumps(lucro(**entrada, reports=reports), ensure_ascii=False),
        "comparar_orcamentos": lambda: json.dumps(comparar_orcamentos(**entrada, reports=reports)),
    }
    if nome not in despacho:
        raise ValueError(f"ferramenta desconhecida: {nome}")
    return despacho[nome]()


def extrair_valor(texto: str) -> float | None:
    achados = RESPOSTA_FINAL.findall(texto)
    return float(achados[-1]) if achados else None


def cliente_padrao() -> anthropic.Anthropic:
    if OPENROUTER:
        return anthropic.Anthropic(
            base_url="https://openrouter.ai/api", auth_token=OPENROUTER, max_retries=TENTATIVAS
        )
    return anthropic.Anthropic(max_retries=TENTATIVAS)


def _resultado(bloco, reports: Path) -> dict:
    try:
        conteudo, falhou = executar(bloco.name, bloco.input, reports), False
    except (ValueError, TypeError, KeyError) as erro:
        conteudo, falhou = f"erro: {erro}", True
    return {"type": "tool_result", "tool_use_id": bloco.id, "content": conteudo, "is_error": falhou}


def _resultados_das_ferramentas(resposta, reports: Path) -> list[dict]:
    return [_resultado(bloco, reports) for bloco in resposta.content if bloco.type == "tool_use"]


def _somar_uso(resposta, entrada: int, saida: int) -> tuple[int, int]:
    return entrada + resposta.usage.input_tokens, saida + resposta.usage.output_tokens


def perguntar(pergunta: str, cliente=None, reports: Path = REPORTS) -> Resposta:
    cliente = cliente or cliente_padrao()
    mensagens = [{"role": "user", "content": pergunta}]
    ferramentas_disponiveis = ferramentas(reports)
    entrada = saida = 0
    for _ in range(MAX_VOLTAS):
        r = cliente.messages.create(
            model=MODELO,
            max_tokens=4096,
            system=SISTEMA,
            tools=ferramentas_disponiveis,
            messages=mensagens,
            output_config={"effort": "low"},
        )
        entrada, saida = _somar_uso(r, entrada, saida)
        if r.stop_reason != "tool_use":
            texto = "".join(bloco.text for bloco in r.content if bloco.type == "text")
            valor = extrair_valor(texto) if r.stop_reason == "end_turn" else None
            return Resposta(texto, valor, r.stop_reason, entrada, saida)
        mensagens += [
            {"role": "assistant", "content": r.content},
            {"role": "user", "content": _resultados_das_ferramentas(r, reports)},
        ]
    return Resposta(
        f"sem resposta final em {MAX_VOLTAS} voltas", None, "max_voltas", entrada, saida
    )


def _orcamentos_uplift(custo_por_contato: float, margem: float, reports: Path) -> pd.DataFrame:
    curvas = pd.read_csv(reports / "50_decisao" / "curvas.csv")
    premissas = json.loads((reports / "50_decisao" / "premissas.json").read_text(encoding="utf-8"))
    uplift = curvas[curvas["estrategia"] == "uplift"]
    return decisao.financeiro(
        uplift, premissas["n_base"], decisao.Premissas(custo_por_contato, margem)
    )


def comparar_orcamentos(custo_por_contato: float, margem: float, reports: Path) -> dict:
    orcamentos = _orcamentos_uplift(custo_por_contato, margem, reports)
    melhor = decisao.melhor_ponto(orcamentos)
    return {
        "porcentagem_recomendada": round(100 * melhor["fracao"], 2),
        "orcamentos": orcamentos[["fracao", "lucro_validacao"]].round(2).to_dict("records"),
    }


def gabarito(reports: Path = REPORTS) -> list[tuple[str, float]]:
    tabela = {nome: pd.read_csv(reports / arquivo) for nome, arquivo in TABELAS.items()}
    efeito = tabela["efeito"].iloc[0]
    segmentos = tabela["segmentos"].set_index(["segmento", "nivel"])["efeito_pp"]
    auuc = tabela["modelos"].query("conjunto == 'teste'").set_index("modelo")["auuc"]
    idade = tabela["influenciados"].set_index("grupo")["idade"]
    curvas = tabela["curvas"].set_index(["estrategia", "fracao"])["incrementais"]
    return [
        (
            "Qual foi o efeito médio da campanha na taxa de compra, em pontos percentuais?",
            efeito["efeito_pp"],
        ),
        (
            "Quantos compradores a mais a campanha gerou entre os clientes tratados?",
            efeito["compras_incrementais"],
        ),
        (
            "Qual o efeito da campanha, em p.p., no decil de clientes que menos gastavam antes?",
            segmentos[("decil_gasto", "D01")],
        ),
        ("Qual a AUUC do S-learner no conjunto de teste?", auuc["S-learner"]),
        (
            "Qual a mediana de idade dos 20% de clientes com maior uplift previsto?",
            idade["20% maior uplift"],
        ),
        (
            "Quantos compradores a mais teremos mandando por uplift para 20% da base?",
            curvas[("uplift", 0.2)],
        ),
        (
            "Qual o lucro incremental de mandar por uplift para 15% da base, com contato a 3 "
            "rublos e margem de 20%?",
            lucro("uplift", 0.15, 3.0, 0.2, reports)["lucro"],
        ),
        (
            "Com contato a 5 rublos e margem de 25%, qual o lucro de mandar por propensão para "
            "30% da base?",
            lucro("propensão", 0.3, 5.0, 0.25, reports)["lucro"],
        ),
        (
            "Qual o lucro de mandar a campanha para a base inteira com contato a 6 rublos e "
            "margem de 20%?",
            lucro("uplift", 1.0, 6.0, 0.2, reports)["lucro"],
        ),
        (
            "Com contato a 6 rublos e margem de 20%, qual porcentagem da base devemos contatar "
            "por uplift, escolhendo a fração de maior lucro_validacao? Responda em %.",
            100 * decisao.melhor_ponto(_orcamentos_uplift(6.0, 0.2, reports))["fracao"],
        ),
    ]


def acertou(resposta: float | None, esperado: float) -> bool:
    return resposta is not None and abs(resposta - esperado) <= TOLERANCIA * max(abs(esperado), 1)


def custo_em_dolares(modelo: str, tokens_entrada: int, tokens_saida: int) -> float:
    if modelo.endswith(":free"):
        return 0.0
    return (
        tokens_entrada * DOLARES_POR_MILHAO["entrada"] + tokens_saida * DOLARES_POR_MILHAO["saida"]
    ) / 1e6


def avaliar(cliente=None, reports: Path = REPORTS) -> pd.DataFrame:
    cliente = cliente or cliente_padrao()
    destino = reports / "60_agente" / "avaliacao.csv"
    linhas = []
    for pergunta, esperado in gabarito(reports):
        r = perguntar(pergunta, cliente, reports)
        linhas.append(
            {
                "pergunta": pergunta,
                "esperado": round(float(esperado), 4),
                "resposta": r.valor,
                "acertou": acertou(r.valor, esperado),
                "stop_reason": r.stop_reason,
                "texto": r.texto,
                "tokens_entrada": r.tokens_entrada,
                "tokens_saida": r.tokens_saida,
            }
        )
        relatorio.salvar_csv(pd.DataFrame(linhas), destino)
    avaliacao = pd.DataFrame(linhas)
    escrever_relatorio(avaliacao, MODELO, reports)
    return avaliacao


def escrever_relatorio(avaliacao: pd.DataFrame, modelo: str, reports: Path = REPORTS) -> None:
    tokens_entrada, tokens_saida = (
        avaliacao["tokens_entrada"].sum(),
        avaliacao["tokens_saida"].sum(),
    )
    texto = relatorio.preencher(
        "agente",
        modelo=modelo,
        acertos=int(avaliacao["acertou"].sum()),
        total=len(avaliacao),
        tolerancia=TOLERANCIA,
        tokens=int(tokens_entrada + tokens_saida),
        custo=custo_em_dolares(modelo, tokens_entrada, tokens_saida),
        tabela=relatorio.tabela(
            avaliacao.drop(columns=["stop_reason", "texto", "tokens_entrada", "tokens_saida"]),
            casas=4,
        ),
    )
    (reports / "agente.md").write_text(texto, encoding="utf-8")
