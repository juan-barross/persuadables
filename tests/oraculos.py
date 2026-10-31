from dataclasses import dataclass

import numpy as np

from persuadables.stats import Efeito, efeito_de


@dataclass(frozen=True)
class Cuped:
    theta: float
    correlacao: float
    efeito_bruto: Efeito
    efeito_ajustado: Efeito


def diferenca_medias(y: np.ndarray, tratado: np.ndarray) -> Efeito:
    y = np.asarray(y, float)
    tratado = np.asarray(tratado).astype(bool)
    y_t, y_c = y[tratado], y[~tratado]
    erro_padrao = np.sqrt(y_t.var(ddof=1) / len(y_t) + y_c.var(ddof=1) / len(y_c))
    return efeito_de(float(y_t.mean() - y_c.mean()), float(erro_padrao))


def cuped(y: np.ndarray, x: np.ndarray, tratado: np.ndarray) -> Cuped:
    y, x = np.asarray(y, float), np.asarray(x, float)
    theta = float(np.cov(y, x, ddof=1)[0, 1] / x.var(ddof=1))
    y_ajustado = y - theta * (x - x.mean())
    return Cuped(
        theta=theta,
        correlacao=float(np.corrcoef(y, x)[0, 1]),
        efeito_bruto=diferenca_medias(y, tratado),
        efeito_ajustado=diferenca_medias(y_ajustado, tratado),
    )
