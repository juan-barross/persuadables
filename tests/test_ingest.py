import gzip
from pathlib import Path

import pandas as pd
import pytest

from persuadables import ingest


def test_fontes_da_x5() -> None:
    assert [f.tabela for f in ingest.fontes("x5")] == ["clients", "uplift_train", "purchases"]


def test_fontes_da_criteo() -> None:
    assert [f.tabela for f in ingest.fontes("criteo")] == ["criteo"]


def test_fontes_sem_filtro_traz_as_quatro() -> None:
    assert len(ingest.fontes()) == 4


def test_converter_csv_gz_para_parquet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ingest, "RAW", tmp_path / "raw")
    monkeypatch.setattr(ingest, "PARQUET", tmp_path / "parquet")
    fonte = ingest.Fonte("clientes", "https://exemplo/clientes.csv.gz", "teste")
    fonte.arquivo.parent.mkdir()
    with gzip.open(fonte.arquivo, "wt") as arquivo:
        arquivo.write("client_id,age\nc1,30\nc2,41\n")
    convertido = pd.read_parquet(ingest.converter(fonte))
    assert convertido.to_dict("list") == {"client_id": ["c1", "c2"], "age": [30, 41]}
