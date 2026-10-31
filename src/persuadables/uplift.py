from dataclasses import dataclass
from pathlib import Path
from typing import Self

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.model_selection import train_test_split
from sklift.metrics import qini_auc_score, qini_curve, uplift_at_k, uplift_auc_score
from sklift.models import ClassTransformation, SoloModel, TwoModels

from persuadables import graficos, manifesto, relatorio, stats

TOPO_ESTREITO = 0.1
TOPO_AVALIADO = 0.3
GRUPO_COMPARADO = 0.2
DECIS = 10
FORA_DO_MODELO = ("client_id", "treatment_flg", "target")
VARIAVEIS_DO_PERFIL = (
    "gasto_total ticket_medio n_transacoes dias_desde_ultima gasto_30d intervalo_medio_dias "
    "ja_resgatou prop_transacoes_com_resgate lojas_distintas idade"
).split()
HIPERPARAMETROS = {
    "n_estimators": 300,
    "learning_rate": 0.03,
    "num_leaves": 31,
    "min_child_samples": 200,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "random_state": stats.SEMENTE,
    "deterministic": True,
    "force_row_wise": True,
    "n_jobs": 1,
    "verbose": -1,
}
CORES = {
    "propensão": graficos.AZUL,
    "S-learner": graficos.LARANJA,
    "T-learner": graficos.VERDE_AGUA,
    "X-learner": graficos.AMARELO,
    "class transformation": graficos.MAGENTA,
}


def classificador() -> LGBMClassifier:
    return LGBMClassifier(**HIPERPARAMETROS)


class Propensao:
    def __init__(self) -> None:
        self.modelo = classificador()

    def fit(self, x: pd.DataFrame, comprou: pd.Series, tratado: pd.Series) -> Self:
        self.modelo.fit(x, comprou)
        return self

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        return self.modelo.predict_proba(x)[:, 1]


class XLearner:
    def __init__(self) -> None:
        self.compra_sem_campanha, self.compra_com_campanha = classificador(), classificador()
        self.efeito_no_controle = LGBMRegressor(**HIPERPARAMETROS)
        self.efeito_nos_tratados = LGBMRegressor(**HIPERPARAMETROS)

    def fit(self, x: pd.DataFrame, comprou: pd.Series, tratado: pd.Series) -> Self:
        tratado, comprou = np.asarray(tratado).astype(bool), np.asarray(comprou)
        x_t, x_c, y_t, y_c = x[tratado], x[~tratado], comprou[tratado], comprou[~tratado]
        self.compra_sem_campanha.fit(x_c, y_c)
        self.compra_com_campanha.fit(x_t, y_t)
        self.efeito_nos_tratados.fit(x_t, y_t - self.compra_sem_campanha.predict_proba(x_t)[:, 1])
        self.efeito_no_controle.fit(x_c, self.compra_com_campanha.predict_proba(x_c)[:, 1] - y_c)
        return self

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        return 0.5 * self.efeito_no_controle.predict(x) + 0.5 * self.efeito_nos_tratados.predict(x)


def modelos() -> dict:
    return {
        "propensão": Propensao(),
        "S-learner": SoloModel(classificador()),
        "T-learner": TwoModels(classificador(), classificador(), method="vanilla"),
        "X-learner": XLearner(),
        "class transformation": ClassTransformation(classificador()),
    }


@dataclass
class Divisao:
    treino: pd.DataFrame
    validacao: pd.DataFrame
    teste: pd.DataFrame


@dataclass
class ResultadoUplift:
    escolhido: str
    metricas: pd.DataFrame
    divisao: Divisao
    diferencas_de_auuc: pd.DataFrame

    @property
    def metricas_no_teste(self) -> pd.DataFrame:
        no_teste = self.metricas[self.metricas["conjunto"] == "teste"].drop(columns="conjunto")
        return no_teste.sort_values("auuc", ascending=False).set_index("modelo")


def dividir(perfil: pd.DataFrame) -> Divisao:
    estrato = perfil["treatment_flg"] * 2 + perfil["target"]
    treino, resto = train_test_split(
        perfil, test_size=0.4, stratify=estrato, random_state=stats.SEMENTE
    )
    validacao, teste = train_test_split(
        resto, test_size=0.5, stratify=estrato.loc[resto.index], random_state=stats.SEMENTE
    )
    return Divisao(treino, validacao, teste.reset_index(drop=True))


def rodar(perfil: pd.DataFrame, reports: Path, dados: Path) -> ResultadoUplift:
    divisao = dividir(perfil)
    conjuntos = {"validação": divisao.validacao, "teste": divisao.teste}
    scores = _treinar_e_prever(divisao, conjuntos, perfil.columns)
    metricas = pd.DataFrame(
        {"modelo": nome, "conjunto": conjunto}
        | avaliar(conjuntos[conjunto], scores[conjunto][nome])
        for nome in scores["teste"]
        for conjunto in conjuntos
    )
    escolhido = melhor_na_validacao(metricas)
    reamostrado = auuc_reamostrado(divisao.teste, scores["teste"])
    metricas = metricas.merge(
        intervalos_de_auuc(reamostrado), on=["modelo", "conjunto"], how="left"
    )
    auuc_no_teste = metricas[metricas["conjunto"] == "teste"].set_index("modelo")["auuc"]
    diferencas = diferencas_de_auuc(reamostrado, auuc_no_teste, escolhido)
    resultado = ResultadoUplift(escolhido, metricas, divisao, diferencas)
    salvar(resultado, scores, perfil, reports, dados)
    return resultado


def _treinar_e_prever(
    divisao: Divisao, conjuntos: dict[str, pd.DataFrame], colunas: pd.Index
) -> dict[str, dict[str, np.ndarray]]:
    variaveis = [coluna for coluna in colunas if coluna not in FORA_DO_MODELO]
    scores = {conjunto: {} for conjunto in conjuntos}
    for nome, modelo in modelos().items():
        modelo.fit(
            divisao.treino[variaveis], divisao.treino["target"], divisao.treino["treatment_flg"]
        )
        for conjunto, dados_do_conjunto in conjuntos.items():
            scores[conjunto][nome] = modelo.predict(dados_do_conjunto[variaveis])
    return scores


def melhor_na_validacao(metricas: pd.DataFrame) -> str:
    validacao = metricas[
        (metricas["conjunto"] == "validação") & (metricas["modelo"] != "propensão")
    ]
    return validacao.sort_values("auuc", ascending=False).iloc[0]["modelo"]


def desfechos(dados: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    return dados["target"].to_numpy(), dados["treatment_flg"].to_numpy()


def pontos_qini(dados: pd.DataFrame, score: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    comprou, tratado = desfechos(dados)
    return qini_curve(comprou, score, tratado)


def avaliar(dados: pd.DataFrame, score: np.ndarray) -> dict:
    comprou, tratado = desfechos(dados)
    clientes, incrementais = pontos_qini(dados, score)
    no_topo = np.interp(TOPO_AVALIADO * len(comprou), clientes, incrementais)

    def uplift_no_topo(fracao: float) -> float:
        return uplift_at_k(comprou, score, tratado, strategy="overall", k=fracao) * stats.EM_PP

    return {
        "auuc": uplift_auc_score(comprou, score, tratado),
        "qini_auc": qini_auc_score(comprou, score, tratado),
        "uplift_topo_estreito_pp": uplift_no_topo(TOPO_ESTREITO),
        "uplift_topo_pp": uplift_no_topo(TOPO_AVALIADO),
        "captura_topo": no_topo / incrementais[-1] if incrementais[-1] else np.nan,
    }


def auuc_reamostrado(teste: pd.DataFrame, scores: dict[str, np.ndarray]) -> pd.DataFrame:
    comprou, tratado = desfechos(teste)

    def auuc_de(linhas: np.ndarray) -> list[float]:
        return [
            uplift_auc_score(comprou[linhas], score[linhas], tratado[linhas])
            for score in scores.values()
        ]

    reamostras = stats.reamostras_por_braco(tratado.astype(bool), stats.REPS_DO_BOOTSTRAP)
    return pd.DataFrame([auuc_de(linhas) for linhas in reamostras], columns=list(scores))


def intervalos_de_auuc(reamostrado: pd.DataFrame) -> pd.DataFrame:
    inferior, superior = stats.intervalo_percentil(reamostrado.to_numpy())
    return pd.DataFrame(
        {
            "modelo": reamostrado.columns,
            "conjunto": "teste",
            "auuc_inf": inferior,
            "auuc_sup": superior,
        }
    )


def diferencas_de_auuc(
    reamostrado: pd.DataFrame, auuc_observado: pd.Series, escolhido: str
) -> pd.DataFrame:
    comparados = [modelo for modelo in reamostrado.columns if modelo != escolhido]
    diferencas = reamostrado[[escolhido]].to_numpy() - reamostrado[comparados].to_numpy()
    inferior, superior = stats.intervalo_percentil(diferencas)
    return pd.DataFrame(
        {
            "comparado": comparados,
            "diferenca": auuc_observado[escolhido] - auuc_observado[comparados].to_numpy(),
            "inf": inferior,
            "sup": superior,
            "empate": (inferior <= 0) & (superior >= 0),
        }
    )


def efeito_observado(clientes: pd.DataFrame) -> dict:
    tratados = clientes.loc[clientes["treatment_flg"] == 1, "target"]
    controle = clientes.loc[clientes["treatment_flg"] == 0, "target"]
    efeito = stats.diferenca_proporcoes(
        tratados.sum(), len(tratados), controle.sum(), len(controle)
    )
    return {
        "n": len(clientes),
        "taxa_t": tratados.mean(),
        "taxa_c": controle.mean(),
        "uplift_pp": efeito.diferenca * stats.EM_PP,
        "ic_inf_pp": efeito.ic_inf * stats.EM_PP,
        "ic_sup_pp": efeito.ic_sup * stats.EM_PP,
    }


def uplift_por_decil(teste: pd.DataFrame, score: np.ndarray) -> pd.DataFrame:
    posto = pd.Series(-score).rank(method="first")
    decil = pd.qcut(posto, DECIS, labels=range(1, DECIS + 1)).astype(int).to_numpy()
    return pd.DataFrame(
        {"faixa": numero} | efeito_observado(clientes) for numero, clientes in teste.groupby(decil)
    )


def quem_e_influenciado(teste: pd.DataFrame, score: np.ndarray) -> pd.DataFrame:
    ordem = np.argsort(-score)
    tamanho = int(len(score) * GRUPO_COMPARADO)
    grupos = {
        "20% maior uplift": teste.iloc[ordem[:tamanho]],
        "20% menor uplift": teste.iloc[ordem[-tamanho:]],
        "todos": teste,
    }
    return pd.DataFrame(
        {"grupo": nome}
        | efeito_observado(clientes)
        | clientes[VARIAVEIS_DO_PERFIL].median().to_dict()
        for nome, clientes in grupos.items()
    )


def salvar(
    resultado: ResultadoUplift, scores: dict, perfil: pd.DataFrame, reports: Path, dados: Path
) -> None:
    teste, escolhido = resultado.divisao.teste, resultado.escolhido
    influenciados = quem_e_influenciado(teste, scores["teste"][escolhido])
    por_decil = {
        nome: uplift_por_decil(teste, scores["teste"][nome]) for nome in (escolhido, "propensão")
    }
    destino = reports / "40_uplift"
    _gravar_tabelas(resultado, scores, influenciados, por_decil, dados, destino)
    manifesto.gravar(
        destino / "manifesto.json", manifesto.montar(perfil, HIPERPARAMETROS, stats.SEMENTE)
    )
    grafico_qini(teste, scores["teste"], reports / "figuras" / "curva_qini.png")
    _escrever_relatorio(resultado, influenciados, por_decil, reports)


def _gravar_tabelas(
    resultado: ResultadoUplift,
    scores: dict,
    influenciados: pd.DataFrame,
    por_decil: dict[str, pd.DataFrame],
    dados: Path,
    destino: Path,
) -> None:
    colunas_do_desfecho = ["client_id", "treatment_flg", "target"]
    partes = {
        "teste": ("scores_teste.parquet", resultado.divisao.teste),
        "validação": ("scores_validacao.parquet", resultado.divisao.validacao),
    }
    for conjunto, (arquivo, parte) in partes.items():
        parte[colunas_do_desfecho].assign(**scores[conjunto]).to_parquet(
            dados / arquivo, index=False
        )
    relatorio.salvar_csv(resultado.metricas, destino / "metricas.csv")
    relatorio.salvar_csv(resultado.diferencas_de_auuc, destino / "diferencas_de_auuc.csv")
    relatorio.salvar_csv(influenciados, destino / "quem_e_influenciado.csv")
    for nome, decis in por_decil.items():
        relatorio.salvar_csv(decis, destino / f"uplift_por_decil_{nome.replace(' ', '_')}.csv")
    (destino / "modelo_escolhido.txt").write_text(resultado.escolhido + "\n", encoding="utf-8")


def _escrever_relatorio(
    resultado: ResultadoUplift,
    influenciados: pd.DataFrame,
    por_decil: dict[str, pd.DataFrame],
    reports: Path,
) -> None:
    escolhido, teste = resultado.escolhido, resultado.divisao.teste
    grupos = influenciados.set_index("grupo")
    no_teste = resultado.metricas_no_teste
    frases = (
        f"- {_frase_da_diferenca(escolhido, linha)}"
        for linha in resultado.diferencas_de_auuc.itertuples()
    )
    texto = relatorio.preencher(
        "uplift",
        semente=stats.SEMENTE,
        reps=stats.REPS_DO_BOOTSTRAP,
        topo=TOPO_AVALIADO,
        topo_estreito=TOPO_ESTREITO,
        n_treino=len(resultado.divisao.treino),
        n_validacao=len(resultado.divisao.validacao),
        n_teste=len(teste),
        escolhido=escolhido,
        tabela_metricas=relatorio.tabela(no_teste.reset_index(), casas=4),
        tabela_diferencas=relatorio.tabela(resultado.diferencas_de_auuc, casas=4),
        leitura_das_diferencas="\n".join(frases),
        efeito_medio_pp=efeito_observado(teste)["uplift_pp"],
        efeito_escolhido_pp=no_teste.loc[escolhido, "uplift_topo_pp"],
        efeito_propensao_pp=no_teste.loc["propensão", "uplift_topo_pp"],
        linhas_por_decil=linhas_por_decil(por_decil[escolhido], por_decil["propensão"]),
        tabela_influenciados=relatorio.tabela(influenciados, casas=2),
        maior=grupos.loc["20% maior uplift"],
        menor=grupos.loc["20% menor uplift"],
    )
    (reports / "uplift.md").write_text(texto, encoding="utf-8")


def _frase_da_diferenca(escolhido: str, linha: object) -> str:
    numeros = f"diferença de AUUC de {linha.diferenca:+.4f} (IC [{linha.inf:.4f}; {linha.sup:.4f}])"
    if linha.empate:
        return f"{escolhido} e {linha.comparado}: empate, {numeros}."
    posicao = "acima" if linha.diferenca > 0 else "abaixo"
    return f"{escolhido} fica {posicao} de {linha.comparado}: {numeros}."


def linhas_por_decil(do_escolhido: pd.DataFrame, da_propensao: pd.DataFrame) -> str:
    return "\n".join(
        f"| {a.faixa} | {a.uplift_pp:+.1f} [{a.ic_inf_pp:.1f}; {a.ic_sup_pp:.1f}] | "
        f"{b.uplift_pp:+.1f} [{b.ic_inf_pp:.1f}; {b.ic_sup_pp:.1f}] | {b.taxa_c:.0%} |"
        for a, b in zip(do_escolhido.itertuples(), da_propensao.itertuples(), strict=True)
    )


def curva_qini(dados: pd.DataFrame, score: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    clientes, incrementais = pontos_qini(dados, score)
    fracoes = np.linspace(0, 1, 101)
    return fracoes, np.interp(fracoes * len(dados), np.r_[0, clientes], np.r_[0, incrementais])


def grafico_qini(teste: pd.DataFrame, scores: dict, destino: Path) -> None:
    fig = graficos.nova_figura(8, 5.2)
    ax = fig.subplots()
    graficos.estilizar(ax)
    curvas = {nome: curva_qini(teste, score) for nome, score in scores.items()}
    total = next(iter(curvas.values()))[1][-1]
    ax.plot([0, 100], [0, total], color=graficos.TEXTO_SECUNDARIO, lw=1.2, ls=graficos.TRACEJADO)
    ax.annotate(
        "envio aleatório",
        xy=(30, total * 0.30),
        xytext=(36, total * 0.12),
        color=graficos.TEXTO_SECUNDARIO,
        fontsize=8.5,
        arrowprops={"arrowstyle": "-", "color": graficos.TEXTO_SECUNDARIO, "lw": 0.8},
    )
    for nome, (fracoes, incrementais) in curvas.items():
        ax.plot(fracoes * 100, incrementais, color=CORES[nome], lw=2, label=nome)
    graficos.rotular_eixos(
        ax,
        "% dos clientes que recebem a campanha (ordenados pelo modelo)",
        "compradores incrementais (conjunto de teste)",
    )
    ax.set_xlim(0, 100)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=9, loc="lower right", title="modelo", title_fontsize=9)
    graficos.titular(
        fig,
        "Curva Qini por modelo",
        f"Conjunto de teste, {relatorio.milhar(len(teste))} clientes",
    )
    graficos.salvar(fig, destino)
