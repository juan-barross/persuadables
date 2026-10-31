import json
import shutil
import warnings
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pytest

from persuadables import decisao, placar, run_sql, uplift

MARGEM_DO_EFEITO_PLANTADO_EM_PP = 5
TITULOS = {
    "placar.md": "# Placar do experimento",
    "uplift.md": "# Modelos de uplift",
    "decisao.md": "# Da métrica para a decisão",
}


@dataclass
class Pipeline:
    dados: Path
    reports: Path
    perfil: pd.DataFrame
    placar: dict
    uplift: uplift.ResultadoUplift
    decisao: decisao.ResultadoDecisao


@pytest.fixture(scope="module")
def pipeline(amostra_base: Path, tmp_path_factory: pytest.TempPathFactory) -> Pipeline:
    raiz = tmp_path_factory.mktemp("pipeline")
    dados, reports = raiz / "parquet", raiz / "reports"
    shutil.copytree(amostra_base, dados)
    reports.mkdir()
    perfil = run_sql.construir_perfil(run_sql.conectar(dados), reports)
    perfil.to_parquet(dados / "perfil_cliente.parquet", index=False)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=FutureWarning)
        resultado_do_placar = placar.rodar(run_sql.conectar(dados), reports)
        resultado_do_uplift = uplift.rodar(perfil, reports, dados)
        resultado_da_decisao = decisao.rodar(dados, reports)
    return Pipeline(
        dados, reports, perfil, resultado_do_placar, resultado_do_uplift, resultado_da_decisao
    )


@pytest.mark.parametrize(("nome", "titulo"), TITULOS.items())
def test_relatorio_comeca_pelo_titulo(pipeline: Pipeline, nome: str, titulo: str) -> None:
    texto = (pipeline.reports / nome).read_text(encoding="utf-8")
    assert texto.startswith(titulo)


def test_relatorio_de_decisao_traz_a_diferenca_com_ic(pipeline: Pipeline) -> None:
    texto = (pipeline.reports / "decisao.md").read_text(encoding="utf-8")
    assert "Diferença para mandar para todos" in texto
    assert "IC [" in texto


@pytest.mark.parametrize(
    "figura", ["efeito_por_segmento", "curva_qini", "orcamento_vs_incrementais"]
)
def test_figura_gerada(pipeline: Pipeline, figura: str) -> None:
    arquivo = pipeline.reports / "figuras" / f"{figura}.png"
    assert arquivo.read_bytes()[:4] == b"\x89PNG"


def test_placar_conta_todos_os_clientes(pipeline: Pipeline) -> None:
    resumo = pipeline.placar
    assert resumo["n_t"] + resumo["n_c"] == len(pipeline.perfil)


def test_sorteio_sem_sinal_de_desvio(pipeline: Pipeline) -> None:
    assert pipeline.placar["p_srm"] > 0.001


def test_balanco_dentro_do_acaso(pipeline: Pipeline) -> None:
    resumo = pipeline.placar
    erro_padrao_do_smd = (2 / min(resumo["n_t"], resumo["n_c"])) ** 0.5
    assert resumo["max_abs_smd"] < 4 * erro_padrao_do_smd


def test_efeito_plantado_aparece_nos_inativos(pipeline: Pipeline) -> None:
    segmentos = pd.read_csv(pipeline.reports / "20_placar_experimento" / "05_segmentos_bh.csv")
    recencia = segmentos[segmentos["segmento"] == "recencia_14d"].set_index("nivel")["efeito_pp"]
    inativos = recencia["sem comprar há mais de 14 dias"]
    ativos = recencia["comprou nos últimos 14 dias"]
    assert inativos > ativos + MARGEM_DO_EFEITO_PLANTADO_EM_PP


def test_divisao_nao_perde_clientes(pipeline: Pipeline) -> None:
    divisao = pipeline.uplift.divisao
    clientes_divididos = len(divisao.treino) + len(divisao.validacao) + len(divisao.teste)
    assert clientes_divididos == len(pipeline.perfil)


@pytest.mark.parametrize(
    ("arquivo", "parte"), [("scores_teste", "teste"), ("scores_validacao", "validacao")]
)
def test_scores_cobrem_a_parte_sem_perder_linhas(
    pipeline: Pipeline, arquivo: str, parte: str
) -> None:
    scores = pd.read_parquet(pipeline.dados / f"{arquivo}.parquet")
    assert len(scores) == len(getattr(pipeline.uplift.divisao, parte))
    assert scores["client_id"].is_unique


@pytest.mark.parametrize("arquivo", ["scores_teste", "scores_validacao"])
def test_scores_sem_valores_faltando(pipeline: Pipeline, arquivo: str) -> None:
    scores = pd.read_parquet(pipeline.dados / f"{arquivo}.parquet")
    assert scores.drop(columns=["client_id"]).notna().all().all()


def test_metricas_do_teste_trazem_ic_do_auuc(pipeline: Pipeline) -> None:
    no_teste = pipeline.uplift.metricas_no_teste
    assert (no_teste["auuc_inf"] <= no_teste["auuc"]).all()
    assert (no_teste["auuc"] <= no_teste["auuc_sup"]).all()


def test_diferencas_de_auuc_comparam_o_escolhido_com_os_outros(pipeline: Pipeline) -> None:
    comparados = pipeline.uplift.diferencas_de_auuc["comparado"]
    assert len(comparados) == len(uplift.CORES) - 1
    assert pipeline.uplift.escolhido not in set(comparados)


def test_manifesto_registra_o_perfil_e_a_semente(pipeline: Pipeline) -> None:
    manifesto = json.loads(
        (pipeline.reports / "40_uplift" / "manifesto.json").read_text(encoding="utf-8")
    )
    assert manifesto["semente"] == 42
    assert manifesto["linhas_do_perfil"] == len(pipeline.perfil)


def test_decisao_fecha_igual_quando_manda_para_todos(pipeline: Pipeline) -> None:
    curvas = pd.read_csv(pipeline.reports / "50_decisao" / "curvas.csv")
    mandando_para_todos = curvas[curvas["fracao"] == 1.0]["incrementais"]
    assert mandando_para_todos.max() - mandando_para_todos.min() == pytest.approx(0, abs=1e-6)


def test_decisao_tem_as_tres_estrategias(pipeline: Pipeline) -> None:
    curvas = pd.read_csv(pipeline.reports / "50_decisao" / "curvas.csv")
    assert set(curvas["estrategia"]) == {"aleatório", "propensão", "uplift"}


def test_decisao_escolhe_a_fracao_dentro_da_faixa(pipeline: Pipeline) -> None:
    r = pipeline.decisao
    assert r.faixa_inf <= r.fracao_escolhida <= r.faixa_sup


def test_diferenca_para_todos_fica_dentro_do_ic(pipeline: Pipeline) -> None:
    r = pipeline.decisao
    assert r.diferenca_inf <= r.diferenca <= r.diferenca_sup
