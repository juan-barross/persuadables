import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from langchain_core.messages import AIMessage, ToolMessage

from persuadables import agente, decisao

ENTRADA_DO_LUCRO = {
    "estrategia": "uplift",
    "fracao": 0.15,
    "custo_por_contato": 3.0,
    "margem": 0.2,
}


class ClienteRoteirizado:
    def __init__(self, respostas: list) -> None:
        self.respostas = iter(respostas)
        self.pedidos = []

    def bind_tools(self, ferramentas, *, strict):
        assert strict
        assert {f["name"] for f in ferramentas} == {"consultar", "lucro", "comparar_orcamentos"}
        return self

    def invoke(self, mensagens) -> AIMessage:
        self.pedidos.append(mensagens.copy())
        return next(self.respostas)


FIM = {"end_turn": "stop", "tool_use": "tool_calls", "max_tokens": "length"}


def resposta(stop_reason: str, *blocos) -> AIMessage:
    return AIMessage(
        content=[b for b in blocos if b["type"] == "text"],
        tool_calls=[b for b in blocos if b["type"] == "tool_call"],
        usage_metadata={"input_tokens": 100, "output_tokens": 20, "total_tokens": 120},
        response_metadata={"finish_reason": FIM[stop_reason]},
    )


def texto(conteudo: str) -> dict:
    return {"type": "text", "text": conteudo}


def chamada(nome: str, entrada: dict) -> dict:
    return {"type": "tool_call", "id": "t1", "name": nome, "args": entrada}


def test_extrai_o_numero_da_ultima_linha() -> None:
    assert agente.extrair_valor("Explicação.\nRESPOSTA: -1234.5") == -1234.5


def test_sem_linha_de_resposta_nao_ha_valor() -> None:
    assert agente.extrair_valor("sem número") is None


def test_numero_com_separador_de_milhar_nao_vira_valor() -> None:
    assert agente.extrair_valor("RESPOSTA: 1.474.895") is None


def test_resposta_so_vale_na_linha_ancorada() -> None:
    assert agente.extrair_valor("a resposta é RESPOSTA: 12 reais") is None


def test_lucro_e_a_mesma_conta_do_simulador(reports_minimos: Path) -> None:
    curvas = pd.read_csv(reports_minimos / "50_decisao" / "curvas.csv")
    premissas = json.loads(
        (reports_minimos / "50_decisao" / "premissas.json").read_text(encoding="utf-8")
    )
    ponto = curvas[(curvas["estrategia"] == "uplift") & (curvas["fracao"] == 0.3)]
    esperado = decisao.financeiro(ponto, premissas["n_base"], decisao.Premissas(4.0, 0.25))
    calculado = agente.lucro("uplift", 0.3, 4.0, 0.25, reports_minimos)
    assert calculado["lucro"] == pytest.approx(esperado["lucro"].iloc[0], abs=0.01)


def test_lucro_traz_a_diferenca_para_mandar_para_todos(reports_minimos: Path) -> None:
    calculado = agente.lucro("uplift", 1.0, 3.0, 0.2, reports_minimos)
    assert calculado["lucro_vs_todos"] == 0


def test_lucro_recusa_fracao_fora_da_grade(reports_minimos: Path) -> None:
    assert "erro" in agente.lucro("uplift", 0.33, 3.0, 0.2, reports_minimos)


def test_comparar_orcamentos_escolhe_pela_validacao_em_uma_chamada(reports_minimos: Path) -> None:
    arquivo = reports_minimos / "50_decisao" / "curvas.csv"
    curvas = pd.read_csv(arquivo)
    curvas.loc[
        (curvas["estrategia"] == "uplift") & (curvas["fracao"] == 0.4), "vendas_validacao"
    ] = 2_000_000
    curvas.to_csv(arquivo, index=False)
    entrada = {"custo_por_contato": 6.0, "margem": 0.25}
    resultado = json.loads(agente.executar("comparar_orcamentos", entrada, reports_minimos))
    pontos = resultado["orcamentos"]
    assert [p["fracao"] for p in pontos] == list(decisao.FRACOES)
    assert resultado["porcentagem_recomendada"] == 40
    assert max(p["lucro_validacao"] for p in pontos) == 2_000_000 * 0.25 - 4_000 * 6


def test_consultar_le_as_tabelas(reports_minimos: Path) -> None:
    linhas = json.loads(
        agente.consultar("SELECT modelo FROM modelos WHERE conjunto = 'teste'", reports_minimos)
    )
    assert {linha["modelo"] for linha in linhas} == {"propensão", "S-learner"}


def test_consultar_recusa_o_que_nao_e_select(reports_minimos: Path) -> None:
    assert agente.consultar("DROP TABLE modelos", reports_minimos).startswith("erro")


def test_consultar_recusa_mais_de_um_comando(reports_minimos: Path) -> None:
    assert agente.consultar("SELECT 1; SELECT 2", reports_minimos).startswith("erro")


def test_consultar_nao_le_arquivos_fora_das_tabelas(reports_minimos: Path) -> None:
    arquivo = (reports_minimos / "50_decisao" / "premissas.json").resolve().as_posix()
    resultado = agente.consultar(f"SELECT * FROM read_text('{arquivo}')", reports_minimos)
    assert "file system operations are disabled" in resultado


def test_consultar_limita_o_tempo(reports_minimos: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(agente, "SEGUNDOS_POR_CONSULTA", 0.2)
    demorada = "SELECT COUNT(*) FROM range(1000000000) a, range(1000000000) b"
    assert "Interrupted" in agente.consultar(demorada, reports_minimos)


def test_ferramentas_descrevem_as_colunas_das_curvas(reports_minimos: Path) -> None:
    consultar = next(f for f in agente.ferramentas(reports_minimos) if f["name"] == "consultar")
    colunas = pd.read_csv(reports_minimos / "50_decisao" / "curvas.csv", nrows=0).columns
    assert f"curvas({', '.join(colunas)})" in consultar["description"]


def test_ferramentas_sao_estritas(reports_minimos: Path) -> None:
    assert all(ferramenta["strict"] for ferramenta in agente.ferramentas(reports_minimos))


def test_executar_recusa_ferramenta_desconhecida(reports_minimos: Path) -> None:
    with pytest.raises(ValueError, match="desconhecida"):
        agente.executar("apagar", {}, reports_minimos)


def test_pergunta_devolve_o_valor_da_resposta(reports_minimos: Path) -> None:
    cliente = ClienteRoteirizado(
        [
            resposta("tool_use", chamada("lucro", ENTRADA_DO_LUCRO)),
            resposta("end_turn", texto("Lucro de cerca de 160 mil.\nRESPOSTA: 159782.5")),
        ]
    )
    r = agente.perguntar("Qual o lucro?", cliente, reports_minimos)
    assert r.valor == 159782.5
    assert r.stop_reason == "end_turn"


def test_pergunta_soma_os_tokens_das_voltas(reports_minimos: Path) -> None:
    cliente = ClienteRoteirizado(
        [
            resposta("tool_use", chamada("lucro", ENTRADA_DO_LUCRO)),
            resposta("end_turn", texto("RESPOSTA: 1")),
        ]
    )
    r = agente.perguntar("Qual o lucro?", cliente, reports_minimos)
    assert (r.tokens_entrada, r.tokens_saida) == (200, 40)


def test_pergunta_devolve_o_resultado_da_ferramenta_ao_modelo(reports_minimos: Path) -> None:
    cliente = ClienteRoteirizado(
        [
            resposta("tool_use", chamada("lucro", ENTRADA_DO_LUCRO)),
            resposta("end_turn", texto("RESPOSTA: 1")),
        ]
    )
    agente.perguntar("Qual o lucro?", cliente, reports_minimos)
    resultado = cliente.pedidos[1][-1]
    assert isinstance(resultado, ToolMessage)
    assert resultado.tool_call_id == "t1"
    assert '"lucro"' in resultado.content


def test_pergunta_cortada_por_limite_de_tokens_fica_sem_valor(reports_minimos: Path) -> None:
    cliente = ClienteRoteirizado([resposta("max_tokens", texto("RESPOSTA: 12"))])
    r = agente.perguntar("Qual o lucro?", cliente, reports_minimos)
    assert (r.valor, r.stop_reason) == (None, "max_tokens")


def test_pergunta_sem_resposta_final_guarda_os_tokens(reports_minimos: Path) -> None:
    chamadas = [resposta("tool_use", chamada("lucro", ENTRADA_DO_LUCRO))] * agente.MAX_VOLTAS
    r = agente.perguntar("Qual o lucro?", ClienteRoteirizado(chamadas), reports_minimos)
    assert (r.valor, r.stop_reason) == (None, "max_voltas")
    assert r.tokens_entrada == 100 * agente.MAX_VOLTAS


@pytest.mark.parametrize("entrada", [{"estrategia": "uplift"}, {**ENTRADA_DO_LUCRO, "extra": 1}])
def test_erro_da_ferramenta_volta_para_o_modelo(entrada: dict, reports_minimos: Path) -> None:
    cliente = ClienteRoteirizado(
        [
            resposta("tool_use", chamada("lucro", entrada)),
            resposta("end_turn", texto("RESPOSTA: 1")),
        ]
    )
    agente.perguntar("Qual o lucro?", cliente, reports_minimos)
    resultado = cliente.pedidos[1][-1]
    assert resultado.status == "error"
    assert resultado.content.startswith("erro: ")


def test_avaliacao_interrompida_guarda_o_que_ja_respondeu(
    reports_minimos: Path, tmp_path: Path
) -> None:
    reports = tmp_path / "copia"
    shutil.copytree(reports_minimos, reports)
    cliente = ClienteRoteirizado([resposta("end_turn", texto("RESPOSTA: 1"))] * 2)
    with pytest.raises(StopIteration):
        agente.avaliar(cliente, reports)
    assert len(pd.read_csv(reports / "60_agente" / "avaliacao.csv")) == 2


def test_gabarito_tem_resposta_numerica_para_toda_pergunta(reports_minimos: Path) -> None:
    perguntas = agente.gabarito(reports_minimos)
    assert all(pd.notna(esperado) for _, esperado in perguntas)


def test_gabarito_escolhe_a_fracao_pela_validacao(reports_minimos: Path) -> None:
    *_, (_, fracao_em_porcentagem) = agente.gabarito(reports_minimos)
    assert fracao_em_porcentagem == pytest.approx(70.0)


def test_acerto_tolera_um_por_cento() -> None:
    assert agente.acertou(100.9, 100)
    assert not agente.acertou(102, 100)


def test_sem_resposta_nao_e_acerto() -> None:
    assert not agente.acertou(None, 100)


@pytest.fixture
def avaliacao_com_um_erro(reports_minimos: Path, tmp_path: Path) -> tuple[pd.DataFrame, Path, int]:
    reports = tmp_path / "copia"
    shutil.copytree(reports_minimos, reports)
    gabarito = agente.gabarito(reports)
    cliente = ClienteRoteirizado(
        [resposta("end_turn", texto(f"RESPOSTA: {esperado}")) for _, esperado in gabarito[:-1]]
        + [resposta("end_turn", texto("não sei"))]
    )
    return agente.avaliar(cliente, reports), reports, len(gabarito)


def test_avaliacao_conta_os_acertos(avaliacao_com_um_erro) -> None:
    avaliacao, _, total = avaliacao_com_um_erro
    assert avaliacao["acertou"].sum() == total - 1


def test_avaliacao_grava_o_texto_e_o_stop_reason(avaliacao_com_um_erro) -> None:
    _, reports, total = avaliacao_com_um_erro
    salvo = pd.read_csv(reports / "60_agente" / "avaliacao.csv")
    assert len(salvo) == total
    assert set(salvo["stop_reason"]) == {"end_turn"}
    assert salvo["texto"].iloc[-1] == "não sei"


def test_avaliacao_grava_o_relatorio(avaliacao_com_um_erro) -> None:
    _, reports, total = avaliacao_com_um_erro
    relatorio = (reports / "agente.md").read_text(encoding="utf-8")
    assert f"**{total - 1} de {total} acertos**" in relatorio


def test_custo_e_zero_em_modelo_gratuito() -> None:
    assert agente.custo_em_dolares("nvidia/nemotron-3-ultra-550b-a55b:free", 10**6, 10**6) == 0


def test_custo_usa_o_preco_do_opus_nos_demais() -> None:
    assert agente.custo_em_dolares("anthropic/claude-opus-5.5", 10**6, 10**6) == 24
