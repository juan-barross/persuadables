# Modelos de uplift

Gerado por `persuadables uplift`. Divisão estratificada por tratamento e desfecho, semente
{semente}: treino {n_treino:,}, validação {n_validacao:,}, teste {n_teste:,}. Todos os modelos usam
LightGBM com os mesmos hiperparâmetros e as variáveis do perfil em SQL. O modelo escolhido
é o de maior AUUC na validação (`{escolhido}`). Os números abaixo são do teste, que nenhum
modelo viu. Hiperparâmetros, versões das bibliotecas e hash do perfil ficam em
`40_uplift/manifesto.json`.

## Placar dos modelos (teste)

{tabela_metricas}

- `auuc` e `qini_auc`: área sob a curva de uplift e sob a curva Qini, normalizadas pelo
  sklift (quanto maior, melhor; 0 = aleatório).
- `auuc_inf` e `auuc_sup`: IC 95% do AUUC por bootstrap pareado, {reps} reamostras.
- `uplift_topo_estreito_pp` e `uplift_topo_pp`: diferença de taxa de compra entre tratados e
  controle dentro dos {topo_estreito:.0%} e dos {topo:.0%} de maior score. Efeito médio no teste:
  {efeito_medio_pp:.2f} p.p.
- `captura_topo`: fração das compras incrementais da base inteira que já está nos {topo:.0%}
  de maior score.

Nos {topo:.0%} de maior score o `{escolhido}` encontra um efeito de {efeito_escolhido_pp:.1f} p.p.,
contra {efeito_propensao_pp:.1f} p.p. nos {topo:.0%} que a propensão escolhe.

![curva Qini](figuras/curva_qini.png)

## Diferença de AUUC entre modelos (teste)

As {reps} reamostras do bootstrap sorteiam clientes dentro de cada braço e valem para todos os
modelos ao mesmo tempo. Diferença é o AUUC do `{escolhido}` menos o do modelo comparado. Se o IC
cobre zero, o placar não separa os dois e a coluna `empate` fica verdadeira.

{tabela_diferencas}

{leitura_das_diferencas}

## Uplift observado por decil de score (teste)

Decil 1 = maior score. Se o modelo funciona, o uplift observado cai do decil 1 ao 10.

| decil | uplift `{escolhido}` (p.p.) | uplift propensão (p.p.) | taxa do controle, propensão |
|---|---:|---:|---:|
{linhas_por_decil}

## Quem é influenciado

Mediana das variáveis do perfil nos 20% com maior uplift previsto pelo `{escolhido}`
contra os 20% com menor, no teste (valores em rublos):

{tabela_influenciados}

Nos 20% de maior uplift a campanha mudou a compra em {maior[uplift_pp]:+.1f} p.p.
(IC [{maior[ic_inf_pp]:.1f}; {maior[ic_sup_pp]:.1f}]). Nos 20% de menor, em
{menor[uplift_pp]:+.1f} p.p. (IC [{menor[ic_inf_pp]:.1f}; {menor[ic_sup_pp]:.1f}]).
Mediana dos mais influenciados contra os menos: {maior[n_transacoes]:.0f} contra
{menor[n_transacoes]:.0f} transações, {maior[gasto_total]:,.0f} contra
{menor[gasto_total]:,.0f} rublos gastos no período, {maior[dias_desde_ultima]:.1f} contra
{menor[dias_desde_ultima]:.1f} dias desde a última compra, idade de {maior[idade]:.0f}
contra {menor[idade]:.0f} anos. Sem a campanha,
{maior[taxa_c]:.0%} deles comprariam, contra {menor[taxa_c]:.0%} no grupo
de menor uplift.
