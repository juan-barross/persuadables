from pathlib import Path

import pytest

from persuadables import run_sql


@pytest.fixture
def pasta_de_sql(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    pasta = tmp_path / "sql" / "teste"
    pasta.mkdir(parents=True)
    (pasta / "02_le.sql").write_text("SELECT a + 1 AS b FROM t")
    (pasta / "01_cria.sql").write_text("CREATE TABLE t AS SELECT 1 AS a")
    monkeypatch.setattr(run_sql, "SQL", tmp_path / "sql")
    return pasta


def test_rodar_pasta_executa_em_ordem(pasta_de_sql: Path, tmp_path: Path) -> None:
    con = run_sql.conectar(tmp_path, obrigatorias=())
    resultados = run_sql.rodar_pasta(con, "teste")
    assert [r.nome for r in resultados] == ["01_cria", "02_le"]
    assert resultados[1].df["b"].item() == 2


def test_rodar_pasta_salva_um_csv_por_arquivo(pasta_de_sql: Path, tmp_path: Path) -> None:
    con = run_sql.conectar(tmp_path, obrigatorias=())
    run_sql.rodar_pasta(con, "teste", tmp_path / "saida")
    assert sorted(p.name for p in (tmp_path / "saida" / "teste").iterdir()) == [
        "01_cria.csv",
        "02_le.csv",
    ]


def test_rodar_pasta_sem_sql_levanta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "sql" / "vazia").mkdir(parents=True)
    monkeypatch.setattr(run_sql, "SQL", tmp_path / "sql")
    con = run_sql.conectar(tmp_path, obrigatorias=())
    with pytest.raises(FileNotFoundError, match="nenhum .sql"):
        run_sql.rodar_pasta(con, "vazia")


@pytest.mark.parametrize("tabela", run_sql.TABELAS_X5)
def test_conectar_exige_as_tabelas_da_x5(tabela: str, amostra_copia: Path) -> None:
    (amostra_copia / f"{tabela}.parquet").unlink()
    with pytest.raises(FileNotFoundError, match=tabela):
        run_sql.conectar(amostra_copia)


def test_conectar_aceita_tabela_opcional_ausente(amostra_copia: Path) -> None:
    con = run_sql.conectar(amostra_copia)
    assert con.sql("SELECT COUNT(*) FROM clients").fetchone()[0] > 0


def test_conectar_define_o_z_do_ic_de_95(tmp_path: Path) -> None:
    con = run_sql.conectar(tmp_path, obrigatorias=())
    z = float(con.sql("SELECT GETVARIABLE('z_95')").fetchone()[0])
    assert z == pytest.approx(1.959964, rel=1e-6)
