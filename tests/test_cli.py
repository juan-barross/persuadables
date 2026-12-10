from pathlib import Path
from types import SimpleNamespace

import pandas as pd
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


@pytest.mark.parametrize(
    "opcoes,pasta", [([], Path("reports")), (["--amostra"], cli.PASTAS_DA_AMOSTRA.reports)]
)
def test_agente_usa_a_base_selecionada(tmp_path, monkeypatch, opcoes, pasta) -> None:
    monkeypatch.chdir(tmp_path)
    pastas = []

    def perguntar(pergunta, reports):
        pastas.append(reports)
        return SimpleNamespace(texto=pergunta, tokens_entrada=0, tokens_saida=0)

    def avaliar(reports):
        pastas.append(reports)
        return pd.DataFrame({"acertou": [True]})

    monkeypatch.setattr(cli.agente, "perguntar", perguntar)
    monkeypatch.setattr(cli.agente, "avaliar", avaliar)
    runner = CliRunner()
    assert runner.invoke(cli.app, [*opcoes, "perguntar", "Qual o efeito?"]).exit_code == 0
    assert runner.invoke(cli.app, [*opcoes, "avaliar-agente"]).exit_code == 0
    assert pastas == [pasta, pasta]
