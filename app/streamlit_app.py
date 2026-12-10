import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from persuadables.decisao import CORES, Premissas, financeiro, melhor_ponto
from persuadables.relatorio import milhar

RAIZ = Path(__file__).resolve().parents[1]
BASES = {
    "X5 RetailHero": RAIZ / "reports",
    "Amostra sintética": RAIZ / "data" / "amostra" / "reports",
}
COLUNAS_DO_DETALHE = {
    "contatos": "contatos",
    "incrementais": "compradores a mais",
    "inf": "IC inf.",
    "sup": "IC sup.",
    "ticket": "ticket dos contatados (₽)",
    "custo": "custo (₽)",
    "lucro": "lucro (₽)",
    "lucro_vs_todos": "lucro menos o de mandar para todos (₽)",
}


def _carregar(pasta: Path) -> tuple[pd.DataFrame, dict]:
    curvas = pd.read_csv(pasta / "curvas.csv")
    premissas = json.loads((pasta / "premissas.json").read_text(encoding="utf-8"))
    return curvas, premissas


def grafico_de_lucro(por_orcamento: pd.DataFrame, fracao: float) -> alt.LayerChart:
    base = alt.Chart(por_orcamento).encode(
        alt.X("fracao:Q", title="% da base que recebe", axis=alt.Axis(format="%")),
        alt.Color(
            "estrategia:N",
            title="estratégia",
            scale=alt.Scale(domain=list(CORES), range=list(CORES.values())),
        ),
    )
    faixas = (
        base.mark_area(opacity=0.15)
        .encode(alt.Y("lucro_inf:Q"), alt.Y2("lucro_sup:Q"))
        .transform_filter("datum.estrategia != 'aleatório'")
    )
    linhas = base.mark_line(strokeWidth=2).encode(
        alt.Y("lucro:Q", title="lucro incremental (₽)"),
        tooltip=[
            "estrategia",
            alt.Tooltip("fracao", format=".0%"),
            alt.Tooltip("lucro", format=",.0f"),
        ],
    )
    orcamento = alt.Chart(pd.DataFrame({"x": [fracao]})).mark_rule(strokeDash=[4, 3]).encode(x="x")
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=CORES["aleatório"]).encode(y="y")
    return (faixas + linhas + zero + orcamento).properties(height=380)


def _barra_lateral(premissas: dict, curvas: pd.DataFrame) -> tuple[Premissas, float]:
    with st.sidebar:
        st.header("Premissas")
        custo = st.slider("Custo por contato (₽)", 0.0, 15.0, premissas["custo_por_contato"], 0.5)
        margem = st.slider("Margem bruta", 0.05, 0.50, premissas["margem"], 0.01)
        compras = st.slider("Compras por comprador incremental", 1.0, 4.0, 1.0, 0.5)
        st.header("Orçamento")
        fracao = st.select_slider(
            "% da base que recebe",
            options=sorted(curvas["fracao"].unique()),
            value=0.3,
            format_func=lambda f: f"{f:.0%}",
        )
    return Premissas(custo, margem, compras), fracao


def _indicadores(por_orcamento: pd.DataFrame, no_orcamento: pd.DataFrame, fracao: float) -> None:
    escolhido, melhor = no_orcamento.loc["uplift"], melhor_ponto(por_orcamento)
    vantagem = escolhido["incrementais"] - no_orcamento.loc["propensão", "incrementais"]
    intervalo_do_lucro = f"[{milhar(escolhido['lucro_inf'])}; {milhar(escolhido['lucro_sup'])}]"
    intervalo_da_diferenca = (
        f"[{milhar(escolhido['lucro_vs_todos_inf'])}; {milhar(escolhido['lucro_vs_todos_sup'])}]"
    )
    indicadores = [
        (
            f"Compradores a mais, uplift em {fracao:.0%}",
            milhar(escolhido["incrementais"]),
            f"{milhar(vantagem, sinal=True)} vs propensão",
        ),
        (
            f"Lucro, uplift em {fracao:.0%}",
            f"₽ {milhar(escolhido['lucro'])}",
            f"IC {intervalo_do_lucro}",
        ),
        (
            "Diferença para mandar para todos",
            f"₽ {milhar(escolhido['lucro_vs_todos'], sinal=True)}",
            f"IC {intervalo_da_diferenca}",
        ),
        (
            "Fração escolhida na validação",
            f"{melhor['fracao']:.0%}",
            f"₽ {milhar(melhor['lucro'])} no teste",
        ),
    ]
    for coluna, (rotulo, valor, detalhe) in zip(
        st.columns(len(indicadores)), indicadores, strict=True
    ):
        coluna.metric(rotulo, valor, detalhe, delta_color="off")


def _detalhe(no_orcamento: pd.DataFrame, fracao: float) -> None:
    st.subheader(f"Detalhe em {fracao:.0%} da base")
    detalhe = no_orcamento[list(COLUNAS_DO_DETALHE)].rename(columns=COLUNAS_DO_DETALHE)
    st.dataframe(detalhe.style.format(milhar), use_container_width=True)
    valor = no_orcamento.loc["uplift", "valor_por_comprador"]
    st.caption(
        f"Valor de um comprador incremental no uplift nesta fração: ₽ {milhar(valor, 1)}, com o "
        "ticket médio de quem recebe. O aleatório é a reta do efeito médio do experimento. "
        "Faixas: IC 95% por bootstrap. A fração escolhida na validação não é a de maior lucro "
        "no teste."
    )


def main() -> None:
    st.set_page_config(page_title="Quem deve receber a campanha?", layout="wide")
    st.title("Quem deve receber a campanha?")
    base = st.sidebar.radio("Base do experimento", list(BASES))
    try:
        curvas, premissas = _carregar(BASES[base] / "50_decisao")
    except FileNotFoundError:
        modo = " --amostra" if base == "Amostra sintética" else ""
        comando = f"persuadables{modo} tudo"
        st.info(f"Gere os relatórios desta base com `uv run {comando}`.")
        st.stop()
    st.caption(
        f"{base} · {milhar(premissas['n_base'])} clientes. "
        "As curvas mostram o lucro estimado no conjunto de teste, em rublos."
    )
    premissas_escolhidas, fracao = _barra_lateral(premissas, curvas)
    por_orcamento = financeiro(curvas, premissas["n_base"], premissas_escolhidas)
    no_orcamento = por_orcamento[por_orcamento["fracao"] == fracao].set_index("estrategia")
    _indicadores(por_orcamento, no_orcamento, fracao)
    st.subheader("Lucro incremental por orçamento")
    st.altair_chart(grafico_de_lucro(por_orcamento, fracao), use_container_width=True)
    _detalhe(no_orcamento, fracao)


main()
