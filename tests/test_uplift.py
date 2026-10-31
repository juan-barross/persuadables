import numpy as np
import pandas as pd
import pytest
from dados_falsos import clientes_ficticios

from persuadables import stats, uplift


def test_efeito_observado_traz_as_taxas_dos_bracos() -> None:
    efeito = uplift.efeito_observado(clientes_ficticios(0.6, 0.5))
    assert efeito["taxa_t"] == pytest.approx(0.6)
    assert efeito["taxa_c"] == pytest.approx(0.5)


def test_efeito_observado_em_pontos_percentuais() -> None:
    assert uplift.efeito_observado(clientes_ficticios(0.6, 0.5))["uplift_pp"] == pytest.approx(10)


def test_efeito_observado_tem_ic_em_volta_do_efeito() -> None:
    efeito = uplift.efeito_observado(clientes_ficticios(0.6, 0.5))
    assert efeito["ic_inf_pp"] < 10 < efeito["ic_sup_pp"]


def test_uplift_por_decil_numera_dez_faixas() -> None:
    clientes = clientes_ficticios(0.6, 0.5)
    decis = uplift.uplift_por_decil(clientes, np.random.default_rng(0).random(len(clientes)))
    assert decis["faixa"].tolist() == list(range(1, 11))


def test_uplift_por_decil_divide_em_faixas_iguais() -> None:
    clientes = clientes_ficticios(0.6, 0.5)
    decis = uplift.uplift_por_decil(clientes, np.random.default_rng(0).random(len(clientes)))
    assert (decis["n"] == 100).all()


def test_dividir_separa_60_20_20() -> None:
    perfil = clientes_ficticios(0.6, 0.5, n=2000).assign(client_id=range(2000))
    divisao = uplift.dividir(perfil)
    assert [len(divisao.treino), len(divisao.validacao), len(divisao.teste)] == [1200, 400, 400]


@pytest.mark.parametrize("parte", ["treino", "validacao", "teste"])
def test_dividir_mantem_a_proporcao_de_tratados(parte: str) -> None:
    perfil = clientes_ficticios(0.6, 0.5, n=2000).assign(client_id=range(2000))
    divisao = uplift.dividir(perfil)
    assert getattr(divisao, parte)["treatment_flg"].mean() == pytest.approx(0.5, abs=0.01)


def test_escolha_do_modelo_ignora_propensao() -> None:
    metricas = pd.DataFrame(
        {
            "modelo": ["propensão", "S-learner", "T-learner"],
            "conjunto": "validação",
            "auuc": [0.9, 0.1, 0.2],
        }
    )
    assert uplift.melhor_na_validacao(metricas) == "T-learner"


def test_modelos_fixam_semente_determinismo_e_threads() -> None:
    parametros = uplift.classificador().get_params()
    assert parametros["random_state"] == stats.SEMENTE
    assert parametros["deterministic"] is True
    assert parametros["n_jobs"] == 1


def test_auuc_reamostrado_tem_uma_linha_por_reamostra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stats, "REPS_DO_BOOTSTRAP", 7)
    clientes = clientes_ficticios(0.6, 0.5)
    scores = {"a": np.random.default_rng(0).random(len(clientes))}
    assert uplift.auuc_reamostrado(clientes, scores).shape == (7, 1)


def test_diferencas_de_auuc_marcam_empate_quando_o_ic_cobre_zero() -> None:
    base = np.random.default_rng(0).normal(0.02, 0.005, 200)
    reamostrado = pd.DataFrame({"S": base, "X": base + np.r_[-0.001, 0.001].repeat(100)})
    observado = pd.Series({"S": 0.02, "X": 0.0195})
    diferencas = uplift.diferencas_de_auuc(reamostrado, observado, "S")
    assert diferencas["empate"].tolist() == [True]


def test_diferencas_de_auuc_nao_marcam_empate_quando_o_ic_exclui_zero() -> None:
    base = np.random.default_rng(0).normal(0.02, 0.005, 200)
    reamostrado = pd.DataFrame({"S": base, "T": base - 0.05})
    observado = pd.Series({"S": 0.02, "T": -0.03})
    diferencas = uplift.diferencas_de_auuc(reamostrado, observado, "S")
    assert diferencas["empate"].tolist() == [False]
    assert diferencas["diferenca"].tolist() == pytest.approx([0.05])


def test_intervalos_de_auuc_trazem_um_ic_por_modelo() -> None:
    reamostrado = pd.DataFrame({"S": np.arange(101.0), "X": np.arange(101.0) * 2})
    intervalos = uplift.intervalos_de_auuc(reamostrado)
    assert intervalos["modelo"].tolist() == ["S", "X"]
    np.testing.assert_allclose(intervalos["auuc_inf"], [2.5, 5.0])
    np.testing.assert_allclose(intervalos["auuc_sup"], [97.5, 195.0])
