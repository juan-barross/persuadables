import numpy as np
import pandas as pd
import pytest
from dados_falsos import (
    INCREMENTAIS_TOTAIS,
    N_BASE,
    PREMISSAS,
    TICKET,
    clientes_ficticios,
    curvas_sinteticas,
)

from persuadables import decisao, stats

CONTEXTO = decisao.ContextoDecisao(
    premissas=decisao.PREMISSAS_PADRAO,
    n_base=N_BASE,
    ticket_base=TICKET,
    modelo_uplift=PREMISSAS["modelo_uplift"],
)
IDX_25_POR_CENTO = 4
IDX_50_POR_CENTO = 9


@pytest.fixture(scope="module")
def por_orcamento() -> pd.DataFrame:
    return decisao.financeiro(curvas_sinteticas(), N_BASE, decisao.PREMISSAS_PADRAO)


def test_sem_efeito_nao_ha_compradores_incrementais() -> None:
    clientes = clientes_ficticios(0.5, 0.5)
    incrementais = decisao.incrementais_por_fracao(
        clientes["target"].to_numpy(float),
        clientes["treatment_flg"].to_numpy(float),
        np.ones(len(clientes)),
        n_base=1000,
    )
    assert incrementais[-1] == pytest.approx(0)


def test_bootstrap_por_pesos_igual_a_repetir_as_linhas() -> None:
    rng = np.random.default_rng(0)
    n = 500
    comprou = (rng.random(n) < 0.6).astype(float)
    tratado = (rng.random(n) < 0.5).astype(float)
    pesos = rng.multinomial(n, np.full(n, 1 / n)).astype(float)
    linhas_repetidas = np.repeat(np.arange(n), pesos.astype(int))

    por_pesos = decisao.incrementais_por_fracao(comprou, tratado, pesos, n)
    repetindo = decisao.incrementais_por_fracao(
        comprou[linhas_repetidas], tratado[linhas_repetidas], np.ones(n), n
    )
    assert por_pesos == pytest.approx(repetindo)


def test_pesos_do_bootstrap_somam_o_tamanho_do_braco_tratado() -> None:
    tratado = np.repeat([True, False], [30, 70])
    for pesos in decisao.pesos_do_bootstrap(tratado, reps=5):
        assert pesos[tratado].sum() == 30


def test_pesos_do_bootstrap_somam_o_tamanho_do_braco_controle() -> None:
    tratado = np.repeat([True, False], [30, 70])
    for pesos in decisao.pesos_do_bootstrap(tratado, reps=5):
        assert pesos[~tratado].sum() == 70


def test_ticket_por_fracao_e_a_media_dos_contatados() -> None:
    ticket = decisao.ticket_por_fracao(np.array([10.0, 20.0, 30.0, 40.0]), np.ones(4))
    assert ticket[[IDX_25_POR_CENTO, IDX_50_POR_CENTO, -1]] == pytest.approx([10, 15, 25])


def test_ticket_por_fracao_ignora_cliente_sem_ticket() -> None:
    ticket = decisao.ticket_por_fracao(np.array([10.0, np.nan, 30.0, 40.0]), np.ones(4))
    assert ticket[[IDX_50_POR_CENTO, -1]] == pytest.approx([10, 80 / 3])


def test_curvas_com_ic_fecham_igual_quando_manda_para_todos(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(stats, "REPS_DO_BOOTSTRAP", 20)
    rng = np.random.default_rng(0)
    teste = clientes_ficticios(0.6, 0.5, n=400).assign(ticket_medio=rng.uniform(100, 900, 400))
    scores = {"propensão": rng.random(400), "uplift": rng.random(400)}
    curvas = decisao.curvas_com_ic(teste, scores, n_base=4000)
    todos = curvas[curvas["fracao"] == 1.0]
    assert todos["vendas_vs_todos"].tolist() == [0, 0]
    assert todos["vendas_vs_todos_inf"].tolist() == [0, 0]
    assert todos["vendas_vs_todos_sup"].tolist() == [0, 0]


def test_aleatorio_esperado_e_uma_reta_a_partir_de_todos() -> None:
    sem_aleatorio = curvas_sinteticas().query("estrategia != 'aleatório'")
    curvas = decisao.com_aleatorio_esperado(sem_aleatorio)
    aleatorio = curvas[curvas["estrategia"] == "aleatório"]
    np.testing.assert_allclose(aleatorio["incrementais"], decisao.FRACOES * INCREMENTAIS_TOTAIS)


def test_aleatorio_esperado_empata_com_todos_em_100_por_cento() -> None:
    sem_aleatorio = curvas_sinteticas().query("estrategia != 'aleatório'")
    curvas = decisao.com_aleatorio_esperado(sem_aleatorio)
    aleatorio = curvas[curvas["estrategia"] == "aleatório"]
    assert (aleatorio["vendas_vs_todos_inf"] <= aleatorio["vendas_vs_todos_sup"]).all()
    assert aleatorio["vendas_vs_todos"].iloc[-1] == 0


def test_valor_por_comprador_e_ticket_vezes_margem_vezes_compras() -> None:
    assert decisao.Premissas(margem=0.2).valor_por_comprador(500) == 100
    assert decisao.Premissas(margem=0.2, compras_por_comprador=2).valor_por_comprador(500) == 200


def test_financeiro_calcula_lucro() -> None:
    curvas = curvas_sinteticas().query("estrategia == 'uplift' and fracao == 1.0")
    linha = decisao.financeiro(curvas, N_BASE, decisao.PREMISSAS_PADRAO).iloc[0]
    receita = INCREMENTAIS_TOTAIS * TICKET * 0.2
    assert linha["lucro"] == pytest.approx(receita - N_BASE * 3.0)


def test_financeiro_diferenca_para_todos_soma_o_custo_poupado() -> None:
    curvas = curvas_sinteticas().query("estrategia == 'aleatório' and fracao == 0.5")
    linha = decisao.financeiro(curvas, N_BASE, decisao.PREMISSAS_PADRAO).iloc[0]
    receita_perdida = 0.5 * INCREMENTAIS_TOTAIS * TICKET * 0.2
    assert linha["lucro_vs_todos"] == pytest.approx(-receita_perdida + 0.5 * N_BASE * 3.0)


def test_melhor_ponto_e_o_de_maior_lucro_na_validacao(por_orcamento: pd.DataFrame) -> None:
    melhor = decisao.melhor_ponto(por_orcamento)
    assert melhor["fracao"] == 0.85
    assert melhor["lucro_validacao"] == pytest.approx(72_250)


def test_faixa_do_melhor_junta_as_fracoes_com_90_por_cento_do_lucro(
    por_orcamento: pd.DataFrame,
) -> None:
    assert decisao.faixa_do_melhor(por_orcamento) == (0.6, 1.0)


def test_resumo_da_escolha_compara_com_mandar_para_todos(por_orcamento: pd.DataFrame) -> None:
    resumo = decisao.resumo_da_escolha(por_orcamento)
    assert resumo.fracao_escolhida == 0.85
    assert resumo.lucro_mandando_para_todos == pytest.approx(70_000)
    assert resumo.diferenca == pytest.approx(resumo.lucro - 70_000)


def test_sensibilidade_traz_um_cenario_por_custo_e_margem() -> None:
    cenarios = decisao.sensibilidade(curvas_sinteticas(), CONTEXTO)
    assert len(cenarios) == len(decisao.CUSTOS_TESTADOS) * len(decisao.MARGENS_TESTADAS)


def test_sensibilidade_no_cenario_padrao_tem_lucro_conhecido() -> None:
    cenarios = decisao.sensibilidade(curvas_sinteticas(), CONTEXTO)
    padrao = cenarios[(cenarios["custo_por_contato"] == 3.0) & (cenarios["margem"] == 0.2)]
    assert padrao["lucro_mandar_para_todos"].item() == pytest.approx(70_000)
    assert padrao["fracao_escolhida"].item() == 0.85


def test_contexto_vira_o_json_das_premissas() -> None:
    assert CONTEXTO.como_dict() == PREMISSAS
