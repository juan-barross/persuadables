from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from persuadables import relatorio, run_sql


@pytest.fixture
def resultados() -> list[run_sql.Resultado]:
    return [
        run_sql.Resultado("cria_tabela", None, 0.1),
        run_sql.Resultado("conta", pd.DataFrame({"n": [3]}), 0.1),
    ]


def test_tabela_formata_milhar_e_decimais() -> None:
    df = pd.DataFrame({"n": [1234567], "taxa": [0.12345], "nome": ["a"]})
    assert relatorio.tabela(df, casas=2).splitlines()[2] == "| 1,234,567 | 0.12 | a |"


def test_tabela_escreve_nd_onde_falta_valor() -> None:
    df = pd.DataFrame({"faltando": [np.nan]})
    assert relatorio.tabela(df).splitlines()[2] == "| n/d |"


def test_milhar_usa_ponto_no_milhar() -> None:
    assert relatorio.milhar(1234567) == "1.234.567"


def test_milhar_usa_virgula_no_decimal() -> None:
    assert relatorio.milhar(1234.56, casas=1) == "1.234,6"


def test_milhar_mostra_o_sinal_quando_pedido() -> None:
    assert relatorio.milhar(1500, sinal=True) == "+1.500"
    assert relatorio.milhar(-1500, sinal=True) == "-1.500"


def test_salvar_csv_guarda_seis_digitos(tmp_path: Path) -> None:
    relatorio.salvar_csv(pd.DataFrame({"x": [1 / 3]}), tmp_path / "pasta" / "a.csv")
    assert (tmp_path / "pasta" / "a.csv").read_text().splitlines() == ["x", "0.333333"]


def test_relatorio_de_consultas_traz_quem_devolve_linhas(resultados) -> None:
    assert "## conta" in relatorio.de_consultas("Título", resultados, "introdução")


def test_relatorio_de_consultas_pula_quem_nao_devolve_linhas(resultados) -> None:
    assert "cria_tabela" not in relatorio.de_consultas("Título", resultados, "introdução")
