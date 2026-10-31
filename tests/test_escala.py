from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from oraculos import cuped

from persuadables import run_sql, stats

COVARIAVEIS = ["f0", "f1", "f2"]
UNICA_QUE_EXPLICA_A_VISITA = "f1"


@pytest.fixture(scope="module")
def criteo_falsa(tmp_path_factory: pytest.TempPathFactory) -> tuple[pd.DataFrame, Path]:
    rng = np.random.default_rng(3)
    n = 60_000
    d = pd.DataFrame({f"f{i}": rng.normal(10 + i, 1 + i / 3, n) for i in range(3)})
    d["treatment"] = (rng.random(n) < 0.85).astype(int)
    p = 0.03 + 0.01 * d["treatment"] + 0.01 * (d["f1"] - 11) / 1.3
    d["visit"] = (rng.random(n) < p.clip(0, 1)).astype(int)
    d["conversion"] = d["visit"] * (rng.random(n) < 0.1)
    d["exposure"] = d["treatment"] * (rng.random(n) < 0.04)
    pasta = tmp_path_factory.mktemp("criteo")
    d.to_parquet(pasta / "criteo.parquet", index=False)
    return d, pasta


def rodar(pasta: Path, nome: str) -> pd.DataFrame:
    con = run_sql.conectar(pasta, obrigatorias=("criteo",))
    return run_sql.rodar_arquivo(con, run_sql.SQL / "30_escala_criteo" / f"{nome}.sql").df


@pytest.mark.parametrize("covariavel", COVARIAVEIS)
def test_reducao_de_variancia_do_cuped_em_sql_bate_com_python(criteo_falsa, covariavel) -> None:
    d, pasta = criteo_falsa
    sql = rodar(pasta, "04_cuped").set_index("covariavel")
    py = cuped(d["visit"], d[covariavel], d["treatment"])
    reducao = stats.reducao_variancia(py.efeito_bruto, py.efeito_ajustado)
    assert sql.loc[covariavel, "reducao_variancia"] == pytest.approx(reducao, abs=1e-9)


@pytest.mark.parametrize("covariavel", COVARIAVEIS)
def test_efeito_do_cuped_em_sql_bate_com_python(criteo_falsa, covariavel) -> None:
    d, pasta = criteo_falsa
    sql = rodar(pasta, "04_cuped").set_index("covariavel")
    py = cuped(d["visit"], d[covariavel], d["treatment"])
    esperado = py.efeito_ajustado.diferenca * stats.EM_PP
    assert sql.loc[covariavel, "efeito_cuped_pp"] == pytest.approx(esperado, abs=1e-9)


def test_cuped_ordena_pela_covariavel_que_explica_a_visita(criteo_falsa) -> None:
    _, pasta = criteo_falsa
    assert rodar(pasta, "04_cuped").iloc[0]["covariavel"] == UNICA_QUE_EXPLICA_A_VISITA


def test_efeito_em_visita_bate_com_python(criteo_falsa) -> None:
    d, pasta = criteo_falsa
    sql = rodar(pasta, "03_efeito").set_index("desfecho")
    t, y = d["treatment"], d["visit"]
    py = stats.diferenca_proporcoes(
        y[t == 1].sum(), (t == 1).sum(), y[t == 0].sum(), (t == 0).sum()
    )
    assert sql.loc["visit", "efeito_pp"] == pytest.approx(py.diferenca * stats.EM_PP)
    assert sql.loc["visit", "ic_inf_pp"] == pytest.approx(py.ic_inf * stats.EM_PP, rel=1e-5)


def test_sorteio_usa_treatment_e_nao_exposure(criteo_falsa) -> None:
    d, pasta = criteo_falsa
    s = rodar(pasta, "01_sorteio").iloc[0]
    assert s["prop_tratamento"] == pytest.approx(d["treatment"].mean())
    assert s["exposicao_controle"] == 0
