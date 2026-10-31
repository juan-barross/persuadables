# Da métrica para a decisão

Gerado por `persuadables decisao`. Curvas estimadas no conjunto de teste e escaladas para a
base do experimento (200,039 clientes). Modelo de uplift: `S-learner`. A fração de envio
é escolhida no conjunto de validação. Lucro, intervalos e diferenças vêm do teste.

## Premissas (em rublos)

| premissa | valor | de onde vem |
|---|---:|---|
| custo por contato | 3.00 | SMS em massa, sem cupom (ajustável no simulador) |
| margem bruta | 20% | típica de varejo alimentar |
| compras por comprador incremental | 1 | conservador: o desfecho só diz se comprou |
| ticket médio da base | 496 | média de `ticket_medio` no perfil, antes do corte |
| ticket médio dos contatados na fração escolhida | 466 | média de `ticket_medio` de quem recebe |
| valor de um comprador incremental na fração escolhida | 93.1 | ticket dos contatados × margem × compras |

O valor de um comprador incremental muda com a fração, porque o ticket médio de quem recebe
muda. Cada linha das tabelas usa o ticket dos clientes contatados naquela fração.

## Resultado

- Mandar para todos: 6,649 compradores a mais
  (IC [4,788; 8,649]), custo de 600,117 e lucro incremental
  de 60,524 (IC [-122,667; 261,536]).
- Metade do resultado com uma fração do custo: mandando por uplift, 30%
  da base já trazem metade dos compradores incrementais de mandar para todos.
- Com 30% do orçamento: uplift traz 3,564
  (IC [2,415; 4,697]), propensão
  951 e aleatório 1,995.
- Fração escolhida na validação: 55% da base por uplift. As frações com lucro
  de validação de pelo menos 90% do melhor vão de 45% a 55%. Dentro dessa
  faixa a validação não separa as frações, então a recomendação é a faixa, não um ponto.
- Lucro no teste nessa fração: 121,635
  (IC [-13,902; 246,462]).
- Diferença para mandar para todos, com as mesmas reamostras nas duas curvas:
  +61,112 (IC [-53,518;
  180,789]). O IC cobre zero: o teste não separa a fração escolhida de mandar para todos.

![orçamento contra compradores incrementais](figuras/orcamento_vs_incrementais.png)

## Tabela por orçamento

`lucro_vs_todos` é o lucro da linha menos o de mandar para todos, com IC 95% por bootstrap
pareado.

| estrategia | fracao | incrementais | inf | sup | ticket | custo | lucro | lucro_vs_todos | lucro_vs_todos_inf | lucro_vs_todos_sup |
|---|---|---|---|---|---|---|---|---|---|---|
| aleatório | 0.1 | 664.92 | 478.79 | 864.87 | 496.79 | 60,011.7 | 6,052.35 | -54,471.16 | -235,382.1 | 110,400.64 |
| propensão | 0.1 | 215.75 | -34.33 | 469.66 | 355.23 | 60,011.7 | -44,683.75 | -105,207.27 | -305,517.51 | 81,640.53 |
| uplift | 0.1 | 1,928.97 | 1,265.96 | 2,601.29 | 343.29 | 60,011.7 | 72,425.99 | 11,902.48 | -184,615.09 | 185,689.34 |
| aleatório | 0.2 | 1,329.83 | 957.58 | 1,729.74 | 496.79 | 120,023.4 | 12,104.7 | -48,418.81 | -209,228.53 | 98,133.9 |
| propensão | 0.2 | 419.4 | -53.43 | 882.81 | 388.75 | 120,023.4 | -87,415.47 | -147,938.98 | -337,971.76 | 36,542.26 |
| uplift | 0.2 | 2,859.08 | 2,022.05 | 3,767.53 | 389.15 | 120,023.4 | 102,501.17 | 41,977.66 | -137,103.96 | 208,902.2 |
| aleatório | 0.3 | 1,994.75 | 1,436.38 | 2,594.61 | 496.79 | 180,035.1 | 18,157.05 | -42,366.46 | -183,074.97 | 85,867.16 |
| propensão | 0.3 | 951.38 | 288.17 | 1,603.65 | 412.7 | 180,035.1 | -101,508.84 | -162,032.36 | -340,650.01 | 15,323.32 |
| uplift | 0.3 | 3,564.46 | 2,415.38 | 4,697.43 | 416.07 | 180,035.1 | 116,578.95 | 56,055.43 | -98,041.16 | 203,980.73 |
| aleatório | 0.5 | 3,324.58 | 2,393.96 | 4,324.35 | 496.79 | 300,058.5 | 30,261.76 | -30,261.76 | -130,767.83 | 61,333.69 |
| propensão | 0.5 | 2,776.46 | 1,702.74 | 3,742.47 | 445.48 | 300,058.5 | -52,686.14 | -113,209.65 | -282,816.59 | 42,653.56 |
| uplift | 0.5 | 4,453.21 | 3,186.85 | 5,828.06 | 459.46 | 300,058.5 | 109,157.79 | 48,634.27 | -76,642.93 | 172,931.53 |
| aleatório | 0.7 | 4,654.41 | 3,351.55 | 6,054.08 | 496.79 | 420,081.9 | 42,366.46 | -18,157.05 | -78,460.7 | 36,800.21 |
| propensão | 0.7 | 4,318.54 | 2,940.89 | 5,704.15 | 464.2 | 420,081.9 | -19,148.14 | -79,671.65 | -199,214.31 | 45,089.68 |
| uplift | 0.7 | 5,277.74 | 3,741.12 | 6,986.59 | 482.85 | 420,081.9 | 89,591.99 | 29,068.48 | -65,551.92 | 130,301.48 |
| aleatório | 1 | 6,649.15 | 4,787.92 | 8,648.69 | 496.79 | 600,117 | 60,523.51 | 0 | 0 | 0 |
| propensão | 1 | 6,649.15 | 4,787.92 | 8,648.69 | 496.79 | 600,117 | 60,523.51 | 0 | 0 | 0 |
| uplift | 1 | 6,649.15 | 4,787.92 | 8,648.69 | 496.79 | 600,117 | 60,523.51 | 0 | 0 | 0 |

## Sensibilidade às premissas

Fração escolhida na validação para mandar por uplift, lucro no teste e diferença para mandar
para todos (com IC), variando custo por contato e margem. Onde o IC da diferença cobre zero, o
teste não separa as duas estratégias.

| custo_por_contato | margem | fracao_escolhida | lucro | lucro_mandar_para_todos | diferenca | diferenca_inf | diferenca_sup |
|---|---|---|---|---|---|---|---|
| 1 | 0.15 | 0.85 | 284,899.16 | 295,441.38 | -10,542.22 | -61,499.09 | 37,143.67 |
| 1 | 0.2 | 0.85 | 436,543.27 | 460,601.51 | -24,058.25 | -92,000.73 | 39,522.94 |
| 1 | 0.3 | 0.85 | 739,831.47 | 790,921.77 | -51,090.3 | -153,004.02 | 44,281.49 |
| 3 | 0.15 | 0.4 | 11,561.2 | -104,636.62 | 116,197.81 | 13,576.01 | 218,345.96 |
| 3 | 0.2 | 0.55 | 121,635.14 | 60,523.51 | 61,111.63 | -53,517.97 | 180,789.34 |
| 3 | 0.3 | 0.55 | 347,484.89 | 390,843.77 | -43,358.88 | -215,303.28 | 136,157.69 |
| 6 | 0.15 | 0.05 | -13,926.62 | -704,753.62 | 690,826.99 | 545,704.32 | 825,045.43 |
| 6 | 0.2 | 0.15 | -459.12 | -539,593.49 | 539,134.37 | 344,777.02 | 717,180.67 |
| 6 | 0.3 | 0.4 | 23,122.39 | -209,273.23 | 232,395.62 | 27,152.03 | 436,691.92 |
| 10 | 0.15 | 0.05 | -53,934.42 | -1,504,909.62 | 1,450,975.19 | 1,305,852.52 | 1,585,193.63 |
| 10 | 0.2 | 0.05 | -38,572.73 | -1,339,749.49 | 1,301,176.76 | 1,107,679.86 | 1,480,134.67 |
| 10 | 0.3 | 0.1 | -1,382.46 | -1,009,429.23 | 1,008,046.77 | 713,270.42 | 1,268,727.06 |
