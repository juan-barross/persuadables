# Placar do experimento

Gerado por `persuadables placar` a partir de `sql/20_placar_experimento/`. Desfecho: `target`
(comprou depois da comunicação). Tratados: 99,981. Controle: 100,058.

## 1. O sorteio está são?

| checagem | resultado | leitura |
|---|---|---|
| proporção de tratados | 0.4998 | esperado 0,5 |
| qui-quadrado (SRM) | p = 0.863 | sem sinal de sorteio torto |
| maior \|SMD\| entre 36 variáveis | 0.0096 | tudo abaixo de 0,1: braços comparáveis |

## 2. Efeito médio

| | controle | tratamento | diferença |
|---|---:|---:|---:|
| taxa de compra | 60.33% | 63.65% | **+3.32 p.p.** |

- IC 95% analítico (Wald, no SQL): [2.90; 3.75] p.p.
- IC 95% por bootstrap (5.000 reamostras): [2.89; 3.74] p.p.
- p-valor: 5.8e-53
- Relativo: +5.5% sobre a taxa do controle.
- Em compras: cerca de **3,322 compradores a mais** entre
  99,981 tratados. Como 60% comprariam de qualquer jeito, cerca de
  95% das compras dos tratados não foram causadas pela campanha.

## 3. Redução de variância (CUPED)

| método | covariáveis | redução da variância | IC encolhe | efeito (p.p.) | IC 95% |
|---|---|---:|---:|---:|---|
| sem ajuste | - | - | - | 3.32 | [2.90; 3.75] |
| CUPED (SQL) | `dias_com_compra` | 14.6% | 7.6% | 3.21 | [2.82; 3.60] |
| CUPED por regressão | 10 do perfil | 19.5% | 10.3% | 3.26 | [2.88; 3.64] |

A redução da variância bate com ρ² da covariável (0.146), como a teoria prevê.
Ela é modesta porque o desfecho é binário: o histórico explica parte de quem compra, mas
longe de tudo. Em termos práticos, um IC 10% mais estreito
equivale a rodar o teste com cerca de 24% mais clientes.
A tabela completa por covariável está em `reports/20_placar_experimento/04_cuped.csv`.

## 4. Poder

- Com 99,981 por braço e taxa-base de 60.3%, o menor efeito detectável
  (α = 5%, poder 80%) é **0.61 p.p.** O efeito observado é cerca de
  5 vezes isso: o teste tinha folga.
- Num decil (cerca de 10 mil por braço) o MDE sobe para **1.94 p.p.**:
  diferenças entre segmentos menores que isso não são confiáveis.

## 5. Métrica de proteção

A base não tem gasto depois da campanha (ADR 0002), então não dá para medir se a campanha
derrubou o ticket. O que dá para ver é o efeito por faixa de ticket histórico: vai de
+1.5 p.p. (decil D09) a +6.3 p.p.
(decil D01). Num próximo teste, o
gasto pós-campanha precisa ser coletado como métrica de proteção definida antes do início.

## 6. Efeito por segmento

37 de 38 segmentos têm efeito diferente de zero depois
da correção de Benjamini-Hochberg (q < 5%). O mais útil é onde o efeito **muda**:

- **Gasto:** decil que menos gasta vs. decil que mais gasta: +5.7 p.p.
  (IC [4.1; 7.4], p = 7.3e-12).
- **Recência:** quartil que comprou há mais tempo vs. o mais recente: +1.8 p.p.
  (IC [0.7; 2.9], p = 1.4e-03).

Todo cliente do experimento comprou nos 23 dias anteriores ao corte, então não existe o
segmento "inativo há mais de 30 dias"; o recorte de recência usa 14 dias e quartis.

![efeito por segmento](figuras/efeito_por_segmento.png)

| segmento | nivel | n_t | n_c | efeito_pp | ic_inf_pp | ic_sup_pp | q_bh |
|---|---|---|---|---|---|---|---|
| decil_frequencia | D01 | 7,753 | 7,978 | 4.391 | 3.038 | 5.744 | 0 |
| decil_frequencia | D02 | 11,039 | 10,993 | 4.463 | 3.2 | 5.726 | 0 |
| decil_frequencia | D03 | 7,812 | 7,740 | 4 | 2.445 | 5.555 | 0 |
| decil_frequencia | D04 | 11,294 | 11,401 | 4.57 | 3.27 | 5.869 | 0 |
| decil_frequencia | D05 | 9,848 | 9,893 | 4.511 | 3.137 | 5.885 | 0 |
| decil_frequencia | D06 | 10,771 | 10,943 | 2.807 | 1.543 | 4.07 | 0 |
| decil_frequencia | D07 | 10,724 | 10,822 | 2.586 | 1.402 | 3.77 | 0 |
| decil_frequencia | D08 | 9,503 | 9,319 | 1.894 | 0.735 | 3.052 | 0.002 |
| decil_frequencia | D09 | 11,087 | 10,916 | 1.977 | 1.051 | 2.903 | 0 |
| decil_frequencia | D10 | 10,150 | 10,053 | 0.764 | 0.043 | 1.484 | 0.039 |
| decil_gasto | D01 | 9,903 | 10,100 | 7.216 | 5.923 | 8.51 | 0 |
| decil_gasto | D02 | 9,999 | 10,005 | 3.885 | 2.514 | 5.256 | 0 |
| decil_gasto | D03 | 9,887 | 10,117 | 3.674 | 2.289 | 5.059 | 0 |
| decil_gasto | D04 | 10,066 | 9,932 | 3.86 | 2.485 | 5.235 | 0 |
| decil_gasto | D05 | 9,916 | 10,093 | 3.401 | 2.055 | 4.747 | 0 |
| decil_gasto | D06 | 9,984 | 10,021 | 3.656 | 2.353 | 4.96 | 0 |
| decil_gasto | D07 | 10,057 | 9,946 | 2.341 | 1.084 | 3.598 | 0 |
| decil_gasto | D08 | 10,051 | 9,954 | 1.36 | 0.164 | 2.556 | 0.028 |
| decil_gasto | D09 | 10,021 | 9,983 | 0.847 | -0.269 | 1.964 | 0.137 |
| decil_gasto | D10 | 10,097 | 9,907 | 1.487 | 0.48 | 2.494 | 0.004 |
| decil_ticket | D01 | 10,019 | 9,984 | 6.337 | 5.03 | 7.643 | 0 |
| decil_ticket | D02 | 9,978 | 10,026 | 4.56 | 3.278 | 5.841 | 0 |
| decil_ticket | D03 | 10,002 | 10,001 | 3.553 | 2.256 | 4.85 | 0 |
| decil_ticket | D04 | 10,061 | 9,944 | 3.139 | 1.825 | 4.452 | 0 |
| decil_ticket | D05 | 9,911 | 10,093 | 2.787 | 1.455 | 4.12 | 0 |
| decil_ticket | D06 | 10,004 | 10,000 | 3.605 | 2.257 | 4.953 | 0 |
| decil_ticket | D07 | 9,878 | 10,126 | 1.788 | 0.428 | 3.148 | 0.011 |
| decil_ticket | D08 | 10,065 | 9,939 | 2.448 | 1.078 | 3.819 | 0.001 |
| decil_ticket | D09 | 9,966 | 10,038 | 1.549 | 0.172 | 2.926 | 0.029 |
| decil_ticket | D10 | 10,097 | 9,907 | 3.576 | 2.195 | 4.957 | 0 |
| fidelidade | já resgatou pontos | 80,053 | 79,840 | 3.136 | 2.669 | 3.604 | 0 |
| fidelidade | nunca resgatou | 19,928 | 20,218 | 3.859 | 2.881 | 4.836 | 0 |
| quartil_recencia | Q1 (1 = mais recente) | 24,378 | 24,320 | 2.376 | 1.692 | 3.06 | 0 |
| quartil_recencia | Q2 (1 = mais recente) | 25,465 | 25,655 | 2.741 | 1.957 | 3.524 | 0 |
| quartil_recencia | Q3 (1 = mais recente) | 25,137 | 24,923 | 3.942 | 3.071 | 4.814 | 0 |
| quartil_recencia | Q4 (1 = mais recente) | 25,001 | 25,160 | 4.167 | 3.309 | 5.025 | 0 |
| recencia_14d | comprou nos últimos 14 dias | 86,671 | 86,771 | 3.266 | 2.82 | 3.711 | 0 |
| recencia_14d | sem comprar há mais de 14 dias | 13,310 | 13,287 | 3.772 | 2.616 | 4.928 | 0 |
