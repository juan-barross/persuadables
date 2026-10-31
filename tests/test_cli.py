from pathlib import Path

import pytest
from typer.testing import CliRunner

from persuadables import cli


def test_cli_lista_os_comandos() -> None:
    ajuda = CliRunner().invoke(cli.app, ["--help"]).output
    for comando in ("baixar", "auditar", "perfil", "placar", "uplift", "decisao", "escala", "tudo"):
        assert comando in ajuda


def test_cli_gera_amostra(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    resultado = CliRunner().invoke(cli.app, ["--amostra", "amostra"])
    assert resultado.exit_code == 0
    assert (tmp_path / "data" / "amostra" / "parquet" / "purchases.parquet").exists()


def test_cli_cria_a_pasta_de_reports_da_amostra(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    CliRunner().invoke(cli.app, ["--amostra", "amostra"])
    assert (tmp_path / "data" / "amostra" / "reports").is_dir()


def test_cli_avisa_quando_falta_tabela_da_x5(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    resultado = CliRunner().invoke(cli.app, ["--amostra", "auditar"])
    assert isinstance(resultado.exception, FileNotFoundError)
