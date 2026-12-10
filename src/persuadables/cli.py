from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd
import typer
from rich.console import Console

from persuadables import agente, decisao, ingest, relatorio, run_sql, uplift
from persuadables import amostra as gerador_de_amostra
from persuadables import escala as prova_de_escala
from persuadables import placar as placar_do_experimento

AMOSTRA = Path("data/amostra")


@dataclass(frozen=True)
class Pastas:
    parquet: Path
    reports: Path


PASTAS_REAIS = Pastas(ingest.PARQUET, Path("reports"))
PASTAS_DA_AMOSTRA = Pastas(AMOSTRA / "parquet", AMOSTRA / "reports")

app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()


@app.callback()
def principal(
    ctx: typer.Context, amostra: bool = typer.Option(False, help="Usa a amostra sintética.")
) -> None:
    ctx.obj = PASTAS_DA_AMOSTRA if amostra else PASTAS_REAIS
    ctx.obj.reports.mkdir(parents=True, exist_ok=True)


@app.command(name="baixar", help="Baixa os CSVs da X5 e da Criteo e converte para Parquet.")
def cmd_baixar(base: str = typer.Option(None, help="x5 ou criteo; vazio baixa as duas.")) -> None:
    for fonte in ingest.fontes(base):
        ingest.baixar(fonte)
        ingest.converter(fonte)
        console.print(f"{fonte.tabela:<14} {fonte.parquet.stat().st_size / 2**20:8.0f} MB")


@app.command(name="amostra", help="Gera a amostra sintética, sem rede.")
def cmd_amostra() -> None:
    console.print(f"amostra em {gerador_de_amostra.gerar(AMOSTRA / 'parquet').as_posix()}")


@app.command(name="auditar", help="Audita as tabelas da X5 e grava reports/auditoria.md.")
def cmd_auditar(ctx: typer.Context) -> None:
    pastas = ctx.obj
    resultados = run_sql.rodar_pasta(conexao(pastas), "00_auditoria", pastas.reports)
    introducao = (
        f"Gerado por `persuadables auditar` sobre `{pastas.parquet.as_posix()}`. "
        f"Data de corte: {run_sql.DATA_DE_CORTE}."
    )
    texto = relatorio.de_consultas("Auditoria dos dados da X5", resultados, introducao)
    (pastas.reports / "auditoria.md").write_text(texto, encoding="utf-8")
    for r in resultados:
        console.print(f"{r.nome:<20} {r.segundos:6.1f} s")


@app.command(name="perfil", help="Monta o perfil do cliente em SQL e grava perfil_cliente.parquet.")
def cmd_perfil(ctx: typer.Context) -> None:
    pastas = ctx.obj
    df = run_sql.construir_perfil(conexao(pastas), pastas.reports)
    df.to_parquet(pastas.parquet / "perfil_cliente.parquet", index=False)
    n_variaveis = len(df.columns) - len(uplift.FORA_DO_MODELO)
    console.print(f"perfil_cliente: {len(df):,} clientes, {n_variaveis} variáveis")


@app.command(name="placar", help="Lê o experimento: sorteio, efeito, CUPED, poder e segmentos.")
def cmd_placar(ctx: typer.Context) -> None:
    pastas = ctx.obj
    r = placar_do_experimento.rodar(conexao(pastas), pastas.reports)
    console.print(
        f"efeito {r['efeito_pp']:+.2f} p.p. [{r['ic_inf_pp']:.2f}; {r['ic_sup_pp']:.2f}], "
        f"SRM p = {r['p_srm']:.3f}, CUPED reduz a variância em {r['cuped_reducao_variancia']:.1%}"
    )


@app.command(name="uplift", help="Treina propensão e modelos de uplift e compara por Qini e AUUC.")
def cmd_uplift(ctx: typer.Context) -> None:
    pastas = ctx.obj
    perfil_cliente = pd.read_parquet(pastas.parquet / "perfil_cliente.parquet")
    r = uplift.rodar(perfil_cliente, pastas.reports, pastas.parquet)
    for nome, linha in r.metricas_no_teste.iterrows():
        console.print(
            f"{nome:<22} AUUC {linha.auuc:.4f} [{linha.auuc_inf:.4f}; {linha.auuc_sup:.4f}]  "
            f"topo {uplift.TOPO_AVALIADO:.0%} {linha.uplift_topo_pp:+.2f} p.p."
        )
    for linha in r.diferencas_de_auuc.itertuples():
        veredito = "empate" if linha.empate else "diferença"
        console.print(
            f"{r.escolhido} contra {linha.comparado}: {linha.diferenca:+.4f} "
            f"[{linha.inf:+.4f}; {linha.sup:+.4f}] ({veredito})"
        )
    console.print(f"escolhido: {r.escolhido}")


@app.command(name="decisao", help="Compara orçamentos por estratégia e grava reports/decisao.md.")
def cmd_decisao(
    ctx: typer.Context,
    custo: float = typer.Option(
        decisao.PREMISSAS_PADRAO.custo_por_contato, help="Custo por contato, em rublos."
    ),
    margem: float = typer.Option(
        decisao.PREMISSAS_PADRAO.margem, help="Margem bruta sobre o ticket."
    ),
) -> None:
    pastas = ctx.obj
    premissas = decisao.Premissas(custo_por_contato=custo, margem=margem)
    r = decisao.rodar(pastas.parquet, pastas.reports, premissas)
    console.print(
        f"uplift para {r.fracao_escolhida:.0%} da base (escolhida na validação, faixa "
        f"{r.faixa_inf:.0%} a {r.faixa_sup:.0%}): lucro no teste {r.lucro:,.0f} "
        f"contra {r.lucro_mandando_para_todos:,.0f} mandando para todos"
    )
    console.print(
        f"diferença {r.diferenca:+,.0f} (IC [{r.diferenca_inf:,.0f}; {r.diferenca_sup:,.0f}])"
    )


@app.command(
    name="escala", help="Roda o placar em SQL nos 14 mi de linhas da Criteo, com tempo e memória."
)
def cmd_escala(ctx: typer.Context) -> None:
    pastas = ctx.obj
    if not (pastas.parquet / "criteo.parquet").exists():
        console.print("sem criteo.parquet: prova de escala pulada")
        return
    con = conexao(pastas, obrigatorias=("criteo",))
    r = prova_de_escala.rodar(con, pastas.reports, pastas.parquet)
    console.print(f"{r.linhas:,} linhas: {r.segundos:.1f} s, pico {r.pico_memoria_mb:,.0f} MB")


@app.command(
    name="perguntar", help="Responde uma pergunta do CRM com o agente (precisa de chave de API)."
)
def cmd_perguntar(ctx: typer.Context, pergunta: str) -> None:
    resposta = agente.perguntar(pergunta, reports=ctx.obj.reports)
    console.print(resposta.texto)
    console.print(f"[dim]{resposta.tokens_entrada + resposta.tokens_saida:,} tokens[/dim]")


@app.command(name="avaliar-agente", help="Mede o agente contra respostas conhecidas.")
def cmd_avaliar_agente(ctx: typer.Context) -> None:
    reports = ctx.obj.reports
    avaliacao = agente.avaliar(reports=reports)
    console.print(f"{avaliacao['acertou'].sum()} de {len(avaliacao)} acertos ({reports}/agente.md)")


@app.command(name="tudo", help="Roda o pipeline inteiro, dos dados à prova de escala.")
def cmd_tudo(ctx: typer.Context) -> None:
    na_amostra = ctx.obj == PASTAS_DA_AMOSTRA
    passos = {
        "dados": cmd_amostra if na_amostra else lambda: cmd_baixar(base=None),
        "auditoria": lambda: cmd_auditar(ctx),
        "perfil": lambda: cmd_perfil(ctx),
        "placar": lambda: cmd_placar(ctx),
        "uplift": lambda: cmd_uplift(ctx),
        "decisão": lambda: cmd_decisao(
            ctx,
            custo=decisao.PREMISSAS_PADRAO.custo_por_contato,
            margem=decisao.PREMISSAS_PADRAO.margem,
        ),
        "escala": lambda: cmd_escala(ctx),
    }
    for nome, passo in passos.items():
        console.rule(nome)
        passo()


def conexao(
    pastas: Pastas, obrigatorias: tuple[str, ...] = run_sql.TABELAS_X5
) -> duckdb.DuckDBPyConnection:
    return run_sql.conectar(pastas.parquet, obrigatorias)


if __name__ == "__main__":
    app()
