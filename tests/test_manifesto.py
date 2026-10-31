import json
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import pytest

from persuadables import manifesto


@pytest.fixture
def perfil() -> pd.DataFrame:
    return pd.DataFrame({"client_id": ["a", "b"], "gasto_total": [10.0, 20.5]})


def test_hash_do_perfil_e_estavel(perfil: pd.DataFrame) -> None:
    assert manifesto.hash_do_perfil(perfil) == manifesto.hash_do_perfil(perfil.copy())


def test_hash_do_perfil_muda_com_um_valor(perfil: pd.DataFrame) -> None:
    alterado = perfil.assign(gasto_total=[10.0, 20.6])
    assert manifesto.hash_do_perfil(alterado) != manifesto.hash_do_perfil(perfil)


def test_manifesto_registra_hiperparametros_semente_e_versoes(perfil: pd.DataFrame) -> None:
    montado = manifesto.montar(perfil, {"n_estimators": 3}, semente=42)
    assert montado["hiperparametros"] == {"n_estimators": 3}
    assert montado["semente"] == 42
    assert montado["versoes"]["lightgbm"] == version("lightgbm")
    assert montado["versoes"]["scikit-uplift"] == version("scikit-uplift")


def test_manifesto_sem_git_deixa_o_sha_vazio(
    perfil: pd.DataFrame, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(manifesto, "_git", lambda *argumentos: None)
    montado = manifesto.montar(perfil, {}, semente=1)
    assert montado["codigo_sha"] is None
    assert montado["alteracoes_nao_commitadas"] is None


def test_manifesto_usa_o_sha_do_git(perfil: pd.DataFrame, monkeypatch: pytest.MonkeyPatch) -> None:
    respostas = {"rev-parse": "abc123", "status": ""}
    monkeypatch.setattr(manifesto, "_git", lambda comando, *resto: respostas[comando])
    montado = manifesto.montar(perfil, {}, semente=1)
    assert montado["codigo_sha"] == "abc123"
    assert montado["alteracoes_nao_commitadas"] is False


def test_gravar_cria_o_json(tmp_path: Path) -> None:
    destino = tmp_path / "40_uplift" / "manifesto.json"
    manifesto.gravar(destino, {"semente": 42})
    assert json.loads(destino.read_text(encoding="utf-8")) == {"semente": 42}
