import numpy as np
import pandas as pd

from persuadables import decisao

N_BASE = 10_000
TICKET = 500.0
INCREMENTAIS_TOTAIS = 1000.0
PREMISSAS = {
    "custo_por_contato": 3.0,
    "margem": 0.2,
    "compras_por_comprador": 1.0,
    "ticket_base": TICKET,
    "n_base": N_BASE,
    "modelo_uplift": "S-learner",
}


def clientes_ficticios(taxa_t: float, taxa_c: float, n: int = 1000) -> pd.DataFrame:
    tratado = np.repeat([1, 0], n // 2)
    comprou = np.r_[np.arange(n // 2) < taxa_t * n / 2, np.arange(n // 2) < taxa_c * n / 2]
    return pd.DataFrame({"treatment_flg": tratado, "target": comprou.astype(int)})


def curvas_sinteticas() -> pd.DataFrame:
    fracoes = decisao.FRACOES
    por_estrategia = {
        "aleatório": INCREMENTAIS_TOTAIS * fracoes,
        "propensão": INCREMENTAIS_TOTAIS * fracoes,
        "uplift": 2 * INCREMENTAIS_TOTAIS * fracoes * (1 - fracoes / 2),
    }
    tabelas = []
    for estrategia, incrementais in por_estrategia.items():
        vendas = incrementais * TICKET
        tabelas.append(
            pd.DataFrame(
                {
                    "estrategia": estrategia,
                    "fracao": fracoes,
                    "incrementais": incrementais,
                    "inf": 0.9 * incrementais,
                    "sup": 1.1 * incrementais,
                    "ticket": TICKET,
                    "vendas": vendas,
                    "vendas_inf": 0.9 * vendas,
                    "vendas_sup": 1.1 * vendas,
                    "vendas_vs_todos": vendas - vendas[-1],
                    "vendas_vs_todos_inf": vendas - 1.1 * vendas[-1],
                    "vendas_vs_todos_sup": vendas - 0.9 * vendas[-1],
                    "vendas_validacao": vendas,
                }
            )
        )
    return pd.concat(tabelas, ignore_index=True)
