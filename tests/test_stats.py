import numpy as np
import pytest
from oraculos import cuped, diferenca_medias
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize

from persuadables import stats

TAMANHO_DO_CUPED = 20_000


def efeito_a_mao(erro_padrao: float, largura: float) -> stats.Efeito:
    return stats.Efeito(
        diferenca=0.0,
        erro_padrao=erro_padrao,
        ic_inf=-largura / 2,
        ic_sup=largura / 2,
        p_valor=1.0,
    )


@pytest.fixture(scope="module")
def experimento_com_covariavel() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(1)
    x = rng.normal(size=TAMANHO_DO_CUPED)
    tratado = rng.integers(0, 2, TAMANHO_DO_CUPED)
    y = 0.6 * x + rng.normal(size=TAMANHO_DO_CUPED) + 0.05 * tratado
    return y, x, tratado


def test_srm_sem_desvio_tem_p_alto() -> None:
    _, p = stats.srm(50_000, 50_000)
    assert p == pytest.approx(1.0)


def test_srm_detecta_sorteio_torto() -> None:
    _, p = stats.srm(50_600, 49_400)
    assert p < 0.001


def test_diferenca_proporcoes_bate_com_a_conta_na_mao() -> None:
    e = stats.diferenca_proporcoes(630, 1000, 600, 1000)
    ep = np.sqrt(0.63 * 0.37 / 1000 + 0.6 * 0.4 / 1000)
    assert e.diferenca == pytest.approx(0.03)
    assert e.erro_padrao == pytest.approx(ep)
    assert e.ic_inf == pytest.approx(0.03 - 1.959964 * ep, rel=1e-5)


def test_efeito_de_sem_erro_padrao_nao_tem_p_valor() -> None:
    assert np.isnan(stats.efeito_de(0.0, 0.0).p_valor)


def test_efeito_de_sem_erro_padrao_tem_ic_de_largura_zero() -> None:
    assert stats.efeito_de(0.0, 0.0).largura == 0


def test_bootstrap_concorda_com_o_ic_analitico() -> None:
    rng = np.random.default_rng(0)
    t = rng.integers(0, 2, 40_000)
    y = (rng.random(40_000) < 0.6 + 0.03 * t).astype(int)
    analitico = diferenca_medias(y, t)
    inf, sup = stats.bootstrap_diferenca(y, t, reps=4000)
    assert inf == pytest.approx(analitico.ic_inf, abs=0.002)
    assert sup == pytest.approx(analitico.ic_sup, abs=0.002)


def test_bootstrap_de_desfecho_continuo_cobre_a_diferenca() -> None:
    rng = np.random.default_rng(1)
    tratado = rng.integers(0, 2, 2000)
    y = rng.normal(10, 2, 2000) + 0.5 * tratado
    inferior, superior = stats.bootstrap_diferenca(y, tratado, reps=300)
    assert inferior < 0.5 < superior


def test_reamostras_por_braco_mantem_o_tamanho_de_cada_braco() -> None:
    tratado = np.repeat([True, False], [30, 70])
    for linhas in stats.reamostras_por_braco(tratado, reps=5):
        assert tratado[linhas].sum() == 30
        assert (~tratado[linhas]).sum() == 70


def test_intervalo_percentil_ignora_nan() -> None:
    amostras = np.r_[np.arange(101.0), np.nan]
    inferior, superior = stats.intervalo_percentil(amostras)
    assert (inferior, superior) == (pytest.approx(2.5), pytest.approx(97.5))


def test_cuped_nao_vicia_o_efeito(experimento_com_covariavel) -> None:
    y, x, tratado = experimento_com_covariavel
    assert cuped(y, x, tratado).efeito_ajustado.diferenca == pytest.approx(0.05, abs=0.02)


def test_cuped_reduz_variancia_em_rho_quadrado(experimento_com_covariavel) -> None:
    y, x, tratado = experimento_com_covariavel
    r = cuped(y, x, tratado)
    reducao = stats.reducao_variancia(r.efeito_bruto, r.efeito_ajustado)
    assert reducao == pytest.approx(r.correlacao**2, abs=0.02)


def test_cuped_estreita_o_ic(experimento_com_covariavel) -> None:
    y, x, tratado = experimento_com_covariavel
    r = cuped(y, x, tratado)
    assert r.efeito_ajustado.largura < r.efeito_bruto.largura


def test_reducao_de_variancia_com_erro_padrao_pela_metade() -> None:
    reducao = stats.reducao_variancia(efeito_a_mao(2, 4), efeito_a_mao(1, 2))
    assert reducao == pytest.approx(0.75)


def test_reducao_de_largura_com_ic_pela_metade() -> None:
    reducao = stats.reducao_largura(efeito_a_mao(2, 4), efeito_a_mao(1, 2))
    assert reducao == pytest.approx(0.5)


def test_mde_bate_com_statsmodels() -> None:
    mde = stats.efeito_minimo_detectavel(0.62, 100_000, 100_000)
    tamanho_de_efeito_cohen = NormalIndPower().solve_power(
        effect_size=None, nobs1=100_000, alpha=0.05, power=0.8, ratio=1.0
    )
    assert proportion_effectsize(0.62 + mde, 0.62) == pytest.approx(
        tamanho_de_efeito_cohen, rel=0.02
    )


@pytest.mark.parametrize(
    "p",
    [
        [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216],
        [0.205, 0.001, 0.074, 0.216, 0.041, 0.008, 0.212, 0.042, 0.06, 0.039],
        [0.01, 0.04, 0.01, 0.5, 0.04, 0.04],
        [0.97, 0.02, 0.999, 1.0, 0.99, 0.5],
    ],
    ids=["ordenado", "embaralhado", "com_empates", "perto_de_um"],
)
def test_benjamini_hochberg_bate_com_statsmodels(p: list[float]) -> None:
    esperado = multipletests(p, method="fdr_bh")[1]
    np.testing.assert_allclose(stats.benjamini_hochberg(np.array(p)), esperado)
