import pandas as pd
import pytest

from persuadables import placar


@pytest.fixture
def segmentos_dois_niveis() -> pd.DataFrame:
    return pd.DataFrame(
        {"segmento": "decil", "nivel": ["D01", "D10"], "efeito_pp": [7.0, 1.0], "ep_pp": [3.0, 4.0]}
    )


def test_segmentos_com_bh_marca_so_os_fortes() -> None:
    segmentos = pd.DataFrame({"z": [10.0, 0.1], "efeito_pp": [5.0, 0.1], "ep_pp": [0.5, 1.0]})
    marcados = placar.segmentos_com_bh(segmentos)
    assert marcados["significativo_bh_5pct"].tolist() == [True, False]


def test_segmentos_com_bh_calcula_o_ic() -> None:
    segmentos = pd.DataFrame({"z": [10.0, 0.1], "efeito_pp": [5.0, 0.1], "ep_pp": [0.5, 1.0]})
    marcados = placar.segmentos_com_bh(segmentos)
    assert marcados["ic_inf_pp"].iloc[0] == pytest.approx(5 - 1.959964 * 0.5)


def test_diferenca_entre_niveis_em_pp(segmentos_dois_niveis: pd.DataFrame) -> None:
    efeito = placar.diferenca_entre_niveis(segmentos_dois_niveis, "decil", "D01", "D10")
    assert efeito.diferenca == 6


def test_diferenca_entre_niveis_soma_os_erros_em_quadratura(
    segmentos_dois_niveis: pd.DataFrame,
) -> None:
    efeito = placar.diferenca_entre_niveis(segmentos_dois_niveis, "decil", "D01", "D10")
    assert efeito.erro_padrao == 5


def test_limites_do_eixo_cobrem_todos_os_ics_e_o_zero() -> None:
    paineis = {
        "a": pd.DataFrame({"ic_inf_pp": [-3.0, 1.0], "ic_sup_pp": [4.0, 20.0]}),
        "b": pd.DataFrame({"ic_inf_pp": [2.0], "ic_sup_pp": [5.0]}),
    }
    inferior, superior = placar.limites_do_eixo(paineis, efeito_medio_pp=3.3)
    assert inferior < -3.0
    assert superior > 20.0


def test_limites_do_eixo_incluem_zero_quando_todos_os_ics_sao_positivos() -> None:
    paineis = {"a": pd.DataFrame({"ic_inf_pp": [2.0], "ic_sup_pp": [5.0]})}
    inferior, _ = placar.limites_do_eixo(paineis, efeito_medio_pp=3.3)
    assert inferior <= 0
