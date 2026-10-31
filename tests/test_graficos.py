from pathlib import Path

from persuadables import graficos


def test_salvar_grafico_gera_png(tmp_path: Path) -> None:
    fig = graficos.nova_figura(2, 2)
    graficos.estilizar(fig.subplots())
    graficos.salvar(fig, tmp_path / "figuras" / "teste.png")
    assert (tmp_path / "figuras" / "teste.png").read_bytes()[:4] == b"\x89PNG"
