import json
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from persuadables import graficos, relatorio, stats

FRACOES = np.round(np.linspace(0.05, 1.0, 20), 2)
FRACOES_NA_TABELA = [0.1, 0.2, 0.3, 0.5, 0.7, 1.0]
CUSTOS_TESTADOS = (1.0, 3.0, 6.0, 10.0)
MARGENS_TESTADAS = (0.15, 0.20, 0.30)
LIMIAR_DA_FAIXA = 0.9
COLUNAS_PROPORCIONAIS_AO_ENVIO = (
    "incrementais",
    "inf",
    "sup",
    "vendas",
    "vendas_inf",
    "vendas_sup",
    "vendas_validacao",
)
COLUNAS_DA_TABELA = [
    "estrategia",
    "fracao",
    "incrementais",
    "inf",
    "sup",
    "ticket",
    "custo",
    "lucro",
    "lucro_vs_todos",
    "lucro_vs_todos_inf",
    "lucro_vs_todos_sup",
]
CORES = {
    "aleatório": graficos.TEXTO_SECUNDARIO,
    "propensão": graficos.AZUL,
    "uplift": graficos.LARANJA,
}


@dataclass(frozen=True)
class Premissas:
    custo_por_contato: float = 3.0
    margem: float = 0.20
    compras_por_comprador: float = 1.0

    def valor_por_comprador(self, ticket: float | pd.Series) -> float | pd.Series:
        return ticket * self.margem * self.compras_por_comprador


PREMISSAS_PADRAO = Premissas()


@dataclass(frozen=True)
class ContextoDecisao:
    premissas: Premissas
    n_base: int
    ticket_base: float
    modelo_uplift: str

    def como_dict(self) -> dict:
        return asdict(self.premissas) | {
            "ticket_base": self.ticket_base,
            "n_base": self.n_base,
            "modelo_uplift": self.modelo_uplift,
        }


@dataclass(frozen=True)
class Entradas:
    teste: pd.DataFrame
    validacao: pd.DataFrame
    contexto: ContextoDecisao


@dataclass(frozen=True)
class ResultadoDecisao:
    fracao_escolhida: float
    faixa_inf: float
    faixa_sup: float
    lucro: float
    lucro_inf: float
    lucro_sup: float
    lucro_mandando_para_todos: float
    diferenca: float
    diferenca_inf: float
    diferenca_sup: float


def rodar(dados: Path, reports: Path, premissas: Premissas = PREMISSAS_PADRAO) -> ResultadoDecisao:
    entradas = _ler_entradas(dados, reports, premissas)
    curvas = calcular_curvas(entradas)
    por_orcamento = financeiro(curvas, entradas.contexto.n_base, premissas)
    _gravar_saidas(curvas, por_orcamento, entradas.contexto, reports)
    return resumo_da_escolha(por_orcamento)


def _ler_entradas(dados: Path, reports: Path, premissas: Premissas) -> Entradas:
    perfil = pd.read_parquet(
        dados / "perfil_cliente.parquet", columns=["client_id", "ticket_medio"]
    )
    modelo_uplift = (reports / "40_uplift" / "modelo_escolhido.txt").read_text().strip()

    def scores_com_ticket(arquivo: str) -> pd.DataFrame:
        scores = pd.read_parquet(dados / arquivo)
        return scores.merge(perfil, on="client_id", how="left", validate="one_to_one")

    contexto = ContextoDecisao(
        premissas=premissas,
        n_base=len(perfil),
        ticket_base=float(perfil["ticket_medio"].mean()),
        modelo_uplift=modelo_uplift,
    )
    return Entradas(
        scores_com_ticket("scores_teste.parquet"),
        scores_com_ticket("scores_validacao.parquet"),
        contexto,
    )


def _gravar_saidas(
    curvas: pd.DataFrame, por_orcamento: pd.DataFrame, contexto: ContextoDecisao, reports: Path
) -> None:
    destino = reports / "50_decisao"
    relatorio.salvar_csv(curvas, destino / "curvas.csv")
    relatorio.salvar_csv(por_orcamento, destino / "financeiro.csv")
    (destino / "premissas.json").write_text(
        json.dumps(contexto.como_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    grafico(curvas, contexto.n_base, reports / "figuras" / "orcamento_vs_incrementais.png")
    texto = texto_do_relatorio(curvas, por_orcamento, contexto)
    (reports / "decisao.md").write_text(texto, encoding="utf-8")


def calcular_curvas(entradas: Entradas) -> pd.DataFrame:
    modelo, n_base = entradas.contexto.modelo_uplift, entradas.contexto.n_base

    def scores_de(dados: pd.DataFrame) -> dict[str, np.ndarray]:
        return {"propensão": dados["propensão"].to_numpy(), "uplift": dados[modelo].to_numpy()}

    no_teste = curvas_com_ic(entradas.teste, scores_de(entradas.teste), n_base)
    na_validacao = vendas_na_validacao(entradas.validacao, scores_de(entradas.validacao), n_base)
    return com_aleatorio_esperado(no_teste.merge(na_validacao, on=["estrategia", "fracao"]))


def _corte_por_fracao(pesos: np.ndarray) -> tuple[np.ndarray, Callable[[np.ndarray], np.ndarray]]:
    clientes_ate_aqui = np.cumsum(pesos)
    contatados = np.maximum((FRACOES * clientes_ate_aqui[-1]).astype(int), 1)
    ultimo = np.searchsorted(clientes_ate_aqui, contatados)
    sobra_do_ultimo = clientes_ate_aqui[ultimo] - contatados

    def acumulado_no_corte(valores: np.ndarray) -> np.ndarray:
        return np.cumsum(pesos * valores)[ultimo] - sobra_do_ultimo * valores[ultimo]

    return contatados, acumulado_no_corte


def incrementais_por_fracao(
    comprou: np.ndarray, tratado: np.ndarray, pesos: np.ndarray, n_base: int
) -> np.ndarray:
    contatados, acumulado_no_corte = _corte_por_fracao(pesos)
    tratados = acumulado_no_corte(tratado)
    compras_t = acumulado_no_corte(comprou * tratado)
    compras_c = acumulado_no_corte(comprou * (1 - tratado))
    with np.errstate(invalid="ignore", divide="ignore"):
        efeito = compras_t / tratados - compras_c / (contatados - tratados)
    return efeito * FRACOES * n_base


def ticket_por_fracao(ticket: np.ndarray, pesos: np.ndarray) -> np.ndarray:
    _, acumulado_no_corte = _corte_por_fracao(pesos)
    conhecido = ~np.isnan(ticket)
    with np.errstate(invalid="ignore", divide="ignore"):
        return acumulado_no_corte(np.where(conhecido, ticket, 0.0)) / acumulado_no_corte(
            conhecido.astype(float)
        )


def curvas_com_ic(teste: pd.DataFrame, scores: dict[str, np.ndarray], n_base: int) -> pd.DataFrame:
    comprou = teste["target"].to_numpy(float)
    tratado = teste["treatment_flg"].to_numpy(float)
    ticket = teste["ticket_medio"].to_numpy(float)
    ordens = {nome: np.argsort(-score, kind="stable") for nome, score in scores.items()}

    def incrementais_e_ticket(
        ordem: np.ndarray, pesos: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        incrementais = incrementais_por_fracao(comprou[ordem], tratado[ordem], pesos[ordem], n_base)
        return incrementais, ticket_por_fracao(ticket[ordem], pesos[ordem])

    forma = (stats.REPS_DO_BOOTSTRAP, len(FRACOES))
    incrementais_reps = {nome: np.empty(forma) for nome in scores}
    vendas_reps = {nome: np.empty(forma) for nome in scores}
    for rep, pesos in enumerate(pesos_do_bootstrap(tratado.astype(bool), stats.REPS_DO_BOOTSTRAP)):
        for nome, ordem in ordens.items():
            incrementais, tickets = incrementais_e_ticket(ordem, pesos)
            incrementais_reps[nome][rep] = incrementais
            vendas_reps[nome][rep] = incrementais * tickets

    return pd.concat(
        _curva_da_estrategia(
            nome,
            *incrementais_e_ticket(ordem, np.ones(len(ordem))),
            incrementais_reps[nome],
            vendas_reps[nome],
        )
        for nome, ordem in ordens.items()
    ).reset_index(drop=True)


def _curva_da_estrategia(
    nome: str,
    incrementais: np.ndarray,
    ticket: np.ndarray,
    incrementais_reps: np.ndarray,
    vendas_reps: np.ndarray,
) -> pd.DataFrame:
    vendas = incrementais * ticket
    inf, sup = stats.intervalo_percentil(incrementais_reps)
    vendas_inf, vendas_sup = stats.intervalo_percentil(vendas_reps)
    contra_todos_inf, contra_todos_sup = stats.intervalo_percentil(
        vendas_reps - vendas_reps[:, [-1]]
    )
    return pd.DataFrame(
        {
            "estrategia": nome,
            "fracao": FRACOES,
            "incrementais": incrementais,
            "inf": inf,
            "sup": sup,
            "ticket": ticket,
            "vendas": vendas,
            "vendas_inf": vendas_inf,
            "vendas_sup": vendas_sup,
            "vendas_vs_todos": vendas - vendas[-1],
            "vendas_vs_todos_inf": contra_todos_inf,
            "vendas_vs_todos_sup": contra_todos_sup,
        }
    )


def vendas_na_validacao(
    validacao: pd.DataFrame, scores: dict[str, np.ndarray], n_base: int
) -> pd.DataFrame:
    comprou = validacao["target"].to_numpy(float)
    tratado = validacao["treatment_flg"].to_numpy(float)
    ticket = validacao["ticket_medio"].to_numpy(float)
    pesos = np.ones(len(validacao))

    def vendas(score: np.ndarray) -> np.ndarray:
        ordem = np.argsort(-score, kind="stable")
        incrementais = incrementais_por_fracao(comprou[ordem], tratado[ordem], pesos, n_base)
        return incrementais * ticket_por_fracao(ticket[ordem], pesos)

    return pd.concat(
        pd.DataFrame({"estrategia": nome, "fracao": FRACOES, "vendas_validacao": vendas(score)})
        for nome, score in scores.items()
    )


def pesos_do_bootstrap(tratado: np.ndarray, reps: int) -> Iterator[np.ndarray]:
    for sorteados in stats.reamostras_por_braco(tratado, reps):
        yield np.bincount(sorteados, minlength=len(tratado)).astype(float)


def com_aleatorio_esperado(curvas: pd.DataFrame) -> pd.DataFrame:
    todos = curvas.loc[(curvas["estrategia"] == "uplift") & (curvas["fracao"] == 1.0)].iloc[0]
    falta_para_todos = FRACOES - 1
    contra_todos_inf = falta_para_todos * todos["vendas_inf"]
    contra_todos_sup = falta_para_todos * todos["vendas_sup"]
    aleatorio = pd.DataFrame(
        {"estrategia": "aleatório", "fracao": FRACOES, "ticket": todos["ticket"]}
        | {coluna: FRACOES * todos[coluna] for coluna in COLUNAS_PROPORCIONAIS_AO_ENVIO}
        | {
            "vendas_vs_todos": falta_para_todos * todos["vendas"],
            "vendas_vs_todos_inf": np.minimum(contra_todos_inf, contra_todos_sup),
            "vendas_vs_todos_sup": np.maximum(contra_todos_inf, contra_todos_sup),
        }
    )
    return pd.concat([aleatorio, curvas]).reset_index(drop=True)[list(curvas.columns)]


def financeiro(curvas: pd.DataFrame, n_base: int, premissas: Premissas) -> pd.DataFrame:
    margem_total = premissas.margem * premissas.compras_por_comprador
    contatos = curvas["fracao"] * n_base
    gasto = contatos * premissas.custo_por_contato
    economia_contra_todos = (1 - curvas["fracao"]) * n_base * premissas.custo_por_contato
    valor = premissas.valor_por_comprador(curvas["ticket"])
    receita = curvas["incrementais"] * valor
    return curvas.assign(
        contatos=contatos,
        custo=gasto,
        valor_por_comprador=valor,
        receita_incremental=receita,
        lucro=receita - gasto,
        lucro_inf=curvas["vendas_inf"] * margem_total - gasto,
        lucro_sup=curvas["vendas_sup"] * margem_total - gasto,
        lucro_validacao=curvas["vendas_validacao"] * margem_total - gasto,
        lucro_vs_todos=curvas["vendas_vs_todos"] * margem_total + economia_contra_todos,
        lucro_vs_todos_inf=curvas["vendas_vs_todos_inf"] * margem_total + economia_contra_todos,
        lucro_vs_todos_sup=curvas["vendas_vs_todos_sup"] * margem_total + economia_contra_todos,
        retorno_por_rublo=receita / gasto,
    )


def melhor_ponto(por_orcamento: pd.DataFrame) -> pd.Series:
    uplift = por_orcamento[por_orcamento["estrategia"] == "uplift"]
    return uplift.loc[uplift["lucro_validacao"].idxmax()]


def faixa_do_melhor(por_orcamento: pd.DataFrame) -> tuple[float, float]:
    uplift = por_orcamento[por_orcamento["estrategia"] == "uplift"]
    lucro = uplift["lucro_validacao"]
    dentro = lucro >= lucro.max() - (1 - LIMIAR_DA_FAIXA) * abs(lucro.max())
    trecho = (~dentro).cumsum()
    do_melhor = uplift[dentro & (trecho == trecho.loc[lucro.idxmax()])]
    return float(do_melhor["fracao"].min()), float(do_melhor["fracao"].max())


def resumo_da_escolha(por_orcamento: pd.DataFrame) -> ResultadoDecisao:
    melhor = melhor_ponto(por_orcamento)
    uplift = por_orcamento[por_orcamento["estrategia"] == "uplift"]
    todos = uplift[uplift["fracao"] == 1.0].iloc[0]
    faixa_inf, faixa_sup = faixa_do_melhor(por_orcamento)
    return ResultadoDecisao(
        fracao_escolhida=melhor["fracao"],
        faixa_inf=faixa_inf,
        faixa_sup=faixa_sup,
        lucro=melhor["lucro"],
        lucro_inf=melhor["lucro_inf"],
        lucro_sup=melhor["lucro_sup"],
        lucro_mandando_para_todos=todos["lucro"],
        diferenca=melhor["lucro_vs_todos"],
        diferenca_inf=melhor["lucro_vs_todos_inf"],
        diferenca_sup=melhor["lucro_vs_todos_sup"],
    )


def sensibilidade(curvas: pd.DataFrame, contexto: ContextoDecisao) -> pd.DataFrame:
    uplift = curvas[curvas["estrategia"] == "uplift"]

    def cenario(custo: float, margem: float) -> dict:
        premissas = replace(contexto.premissas, custo_por_contato=custo, margem=margem)
        r = resumo_da_escolha(financeiro(uplift, contexto.n_base, premissas))
        return {
            "custo_por_contato": custo,
            "margem": margem,
            "fracao_escolhida": r.fracao_escolhida,
            "lucro": r.lucro,
            "lucro_mandar_para_todos": r.lucro_mandando_para_todos,
            "diferenca": r.diferenca,
            "diferenca_inf": r.diferenca_inf,
            "diferenca_sup": r.diferenca_sup,
        }

    return pd.DataFrame(cenario(c, m) for c in CUSTOS_TESTADOS for m in MARGENS_TESTADAS)


def texto_do_relatorio(
    curvas: pd.DataFrame, por_orcamento: pd.DataFrame, contexto: ContextoDecisao
) -> str:
    pontos = por_orcamento.set_index(["estrategia", "fracao"])
    uplift = pontos.loc["uplift"]
    melhor = melhor_ponto(por_orcamento)
    faixa_inf, faixa_sup = faixa_do_melhor(por_orcamento)
    na_tabela = por_orcamento[por_orcamento["fracao"].isin(FRACOES_NA_TABELA)]
    metade_dos_incrementais = uplift.loc[1.0, "incrementais"] / 2
    return relatorio.preencher(
        "decisao",
        **contexto.como_dict(),
        todos=uplift.loc[1.0],
        melhor=melhor,
        faixa_inf=faixa_inf,
        faixa_sup=faixa_sup,
        leitura_da_diferenca=_leitura_da_diferenca(melhor),
        fracao_metade=uplift.index[uplift["incrementais"] >= metade_dos_incrementais].min(),
        com_30_uplift=pontos.loc[("uplift", 0.3)],
        com_30_propensao=pontos.loc[("propensão", 0.3)],
        com_30_aleatorio=pontos.loc[("aleatório", 0.3)],
        tabela_orcamento=relatorio.tabela(
            na_tabela[COLUNAS_DA_TABELA].sort_values(["fracao", "estrategia"]), casas=2
        ),
        tabela_sensibilidade=relatorio.tabela(sensibilidade(curvas, contexto), casas=2),
    )


def _leitura_da_diferenca(melhor: pd.Series) -> str:
    if melhor["lucro_vs_todos_inf"] > 0:
        return "O IC fica acima de zero: o teste sustenta que a fração escolhida rende mais."
    if melhor["lucro_vs_todos_sup"] < 0:
        return "O IC fica abaixo de zero: o teste sustenta que mandar para todos rende mais."
    return "O IC cobre zero: o teste não separa a fração escolhida de mandar para todos."


def grafico(curvas: pd.DataFrame, n_base: int, destino: Path) -> None:
    fig = graficos.nova_figura(8, 5)
    ax = fig.subplots()
    graficos.estilizar(ax)
    for nome, cor in CORES.items():
        estrategia = curvas[curvas["estrategia"] == nome]
        x, y = estrategia["fracao"] * 100, estrategia["incrementais"]
        if nome == "aleatório":
            ax.plot(x, y, color=cor, lw=2, ls=graficos.TRACEJADO)
        else:
            ax.fill_between(x, estrategia["inf"], estrategia["sup"], color=cor, alpha=0.14, lw=0)
            ax.plot(x, y, color=cor, lw=2)
        rotulo = len(estrategia) // 4
        ax.annotate(
            nome,
            (x.iloc[rotulo], y.iloc[rotulo]),
            xytext=(4, 6),
            textcoords="offset points",
            color=graficos.TEXTO,
            fontsize=9,
        )
    graficos.rotular_eixos(
        ax,
        "% da base que recebe a campanha (orçamento)",
        f"compradores incrementais (base de {relatorio.milhar(n_base)})",
    )
    ax.set_xlim(0, 100)
    ax.set_ylim(bottom=0)
    graficos.titular(
        fig,
        "Compradores incrementais por orçamento e estratégia",
        "Faixas: IC 95% por bootstrap no conjunto de teste. Tracejado: envio aleatório. "
        "100% = mandar para todos.",
        espaco_topo=0.89,
    )
    graficos.salvar(fig, destino)
