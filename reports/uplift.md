# Modelos de uplift

Gerado por `persuadables uplift`. Divisão estratificada por tratamento e desfecho, semente
42: treino 120,023, validação 40,008, teste 40,008. Todos os modelos usam
LightGBM com os mesmos hiperparâmetros e as variáveis do perfil em SQL. O modelo escolhido
é o de maior AUUC na validação (`S-learner`). Os números abaixo são do teste, que nenhum
modelo viu. Hiperparâmetros, versões das bibliotecas e hash do perfil ficam em
`40_uplift/manifesto.json`.

## Placar dos modelos (teste)

| modelo | auuc | qini_auc | uplift_topo_estreito_pp | uplift_topo_pp | captura_topo | auuc_inf | auuc_sup |
|---|---|---|---|---|---|---|---|
| S-learner | 0.0171 | 0.0109 | 9.643 | 5.9396 | 0.531 | 0.0068 | 0.0276 |
| X-learner | 0.012 | 0.0076 | 10.9881 | 5.5672 | 0.4991 | 0.0025 | 0.0226 |
| class transformation | 0.0103 | 0.0066 | 6.8605 | 4.5916 | 0.4126 | 0.0008 | 0.0195 |
| T-learner | 0.0077 | 0.005 | 8.8452 | 3.9338 | 0.352 | -0.0024 | 0.0177 |
| propensão | -0.0068 | -0.0044 | 1.0785 | 1.5853 | 0.1428 | -0.0158 | 0.003 |

- `auuc` e `qini_auc`: área sob a curva de uplift e sob a curva Qini, normalizadas pelo
  sklift (quanto maior, melhor; 0 = aleatório).
- `auuc_inf` e `auuc_sup`: IC 95% do AUUC por bootstrap pareado, 500 reamostras.
- `uplift_topo_estreito_pp` e `uplift_topo_pp`: diferença de taxa de compra entre tratados e
  controle dentro dos 10% e dos 30% de maior score. Efeito médio no teste:
  3.32 p.p.
- `captura_topo`: fração das compras incrementais da base inteira que já está nos 30%
  de maior score.

Nos 30% de maior score o `S-learner` encontra um efeito de 5.9 p.p.,
contra 1.6 p.p. nos 30% que a propensão escolhe.

![curva Qini](figuras/curva_qini.png)

## Diferença de AUUC entre modelos (teste)

As 500 reamostras do bootstrap sorteiam clientes dentro de cada braço e valem para todos os
modelos ao mesmo tempo. Diferença é o AUUC do `S-learner` menos o do modelo comparado. Se o IC
cobre zero, o placar não separa os dois e a coluna `empate` fica verdadeira.

| comparado | diferenca | inf | sup | empate |
|---|---|---|---|---|
| propensão | 0.0239 | 0.0086 | 0.0384 | False |
| T-learner | 0.0094 | 0.0015 | 0.0184 | False |
| X-learner | 0.0051 | -0.0014 | 0.0117 | True |
| class transformation | 0.0068 | -0.0019 | 0.0158 | True |

- S-learner fica acima de propensão: diferença de AUUC de +0.0239 (IC [0.0086; 0.0384]).
- S-learner fica acima de T-learner: diferença de AUUC de +0.0094 (IC [0.0015; 0.0184]).
- S-learner e X-learner: empate, diferença de AUUC de +0.0051 (IC [-0.0014; 0.0117]).
- S-learner e class transformation: empate, diferença de AUUC de +0.0068 (IC [-0.0019; 0.0158]).

## Uplift observado por decil de score (teste)

Decil 1 = maior score. Se o modelo funciona, o uplift observado cai do decil 1 ao 10.

| decil | uplift `S-learner` (p.p.) | uplift propensão (p.p.) | taxa do controle, propensão |
|---|---:|---:|---:|
| 1 | +9.7 [6.6; 12.7] | +1.1 [-0.1; 2.3] | 95% |
| 2 | +4.6 [1.5; 7.7] | +1.0 [-0.9; 2.9] | 89% |
| 3 | +3.6 [0.5; 6.7] | +2.5 [0.1; 4.8] | 82% |
| 4 | +1.0 [-2.0; 4.1] | +2.9 [0.3; 5.6] | 73% |
| 5 | +3.1 [0.1; 6.1] | +6.2 [3.2; 9.1] | 63% |
| 6 | +2.4 [-0.6; 5.3] | +5.4 [2.3; 8.4] | 56% |
| 7 | +2.1 [-0.8; 5.0] | +2.3 [-0.8; 5.4] | 50% |
| 8 | +1.9 [-1.0; 4.7] | +5.8 [2.7; 8.9] | 40% |
| 9 | +2.7 [0.0; 5.3] | +3.9 [1.0; 6.9] | 32% |
| 10 | +1.1 [-1.7; 3.8] | +1.5 [-1.1; 4.2] | 23% |

## Quem é influenciado

Mediana das variáveis do perfil nos 20% com maior uplift previsto pelo `S-learner`
contra os 20% com menor, no teste (valores em rublos):

| grupo | n | taxa_t | taxa_c | uplift_pp | ic_inf_pp | ic_sup_pp | gasto_total | ticket_medio | n_transacoes | dias_desde_ultima | gasto_30d | intervalo_medio_dias | ja_resgatou | prop_transacoes_com_resgate | lojas_distintas | idade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20% maior uplift | 8,001 | 0.54 | 0.47 | 7.15 | 4.96 | 9.33 | 2,869 | 288.99 | 10 | 7.38 | 766.71 | 9.17 | 1 | 0.07 | 2 | 58 |
| 20% menor uplift | 8,001 | 0.76 | 0.74 | 1.89 | -0.02 | 3.8 | 12,969.56 | 443.37 | 31 | 2.46 | 3,444.21 | 3.36 | 1 | 0.03 | 3 | 39 |
| todos | 40,008 | 0.64 | 0.6 | 3.32 | 2.37 | 4.27 | 6,110.61 | 394.85 | 15 | 4.42 | 1,804 | 6.17 | 1 | 0.04 | 2 | 45 |

Nos 20% de maior uplift a campanha mudou a compra em +7.1 p.p.
(IC [5.0; 9.3]). Nos 20% de menor, em
+1.9 p.p. (IC [-0.0; 3.8]).
Mediana dos mais influenciados contra os menos: 10 contra
31 transações, 2,869 contra
12,970 rublos gastos no período, 7.4 contra
2.5 dias desde a última compra, idade de 58
contra 39 anos. Sem a campanha,
47% deles comprariam, contra 74% no grupo
de menor uplift.
