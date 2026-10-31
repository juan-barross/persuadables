import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from dados_falsos import PREMISSAS, curvas_sinteticas

from persuadables import amostra


@pytest.fixture(scope="session")
def amostra_base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return amostra.gerar(tmp_path_factory.mktemp("amostra"), n_clientes=2000)


@pytest.fixture
def amostra_copia(amostra_base: Path, tmp_path: Path) -> Path:
    destino = tmp_path / "parquet"
    shutil.copytree(amostra_base, destino)
    return destino


def _gravar(tabela: pd.DataFrame, caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tabela.to_csv(caminho, index=False)


@pytest.fixture
def reports_minimos(tmp_path: Path) -> Path:
    reports = tmp_path / "reports"
    _gravar(
        pd.DataFrame({"efeito_pp": [3.3], "compras_incrementais": [3300.0]}),
        reports / "20_placar_experimento" / "03_efeito.csv",
    )
    _gravar(
        pd.DataFrame({"segmento": ["decil_gasto"], "nivel": ["D01"], "efeito_pp": [7.2]}),
        reports / "20_placar_experimento" / "05_segmentos_bh.csv",
    )
    _gravar(
        pd.DataFrame({"covariavel": ["gasto_total"], "reducao_variancia": [0.2]}),
        reports / "20_placar_experimento" / "04_cuped.csv",
    )
    _gravar(
        pd.DataFrame(
            {
                "modelo": ["propensão", "S-learner"],
                "conjunto": "teste",
                "auuc": [-0.007, 0.0148],
            }
        ),
        reports / "40_uplift" / "metricas.csv",
    )
    _gravar(
        pd.DataFrame({"grupo": ["20% maior uplift", "todos"], "idade": [58.0, 45.0]}),
        reports / "40_uplift" / "quem_e_influenciado.csv",
    )
    _gravar(curvas_sinteticas(), reports / "50_decisao" / "curvas.csv")
    (reports / "50_decisao" / "premissas.json").write_text(
        json.dumps(PREMISSAS, ensure_ascii=False), encoding="utf-8"
    )
    return reports
