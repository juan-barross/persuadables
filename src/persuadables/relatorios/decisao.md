# Da métrica para a decisão

Gerado por `persuadables decisao`. Curvas estimadas no conjunto de teste e escaladas para a
base do experimento ({n_base:,} clientes). Modelo de uplift: `{modelo_uplift}`. A fração de envio
é escolhida no conjunto de validação. Lucro, intervalos e diferenças vêm do teste.

## Premissas (em rublos)

| premissa | valor | de onde vem |
|---|---:|---|
| custo por contato | {custo_por_contato:.2f} | SMS em massa, sem cupom (ajustável no simulador) |
| margem bruta | {margem:.0%} | típica de varejo alimentar |
| compras por comprador incremental | {compras_por_comprador:.0f} | conservador: o desfecho só diz se comprou |
| ticket médio da base | {ticket_base:.0f} | média de `ticket_medio` no perfil, antes do corte |
| ticket médio dos contatados na fração escolhida | {melhor[ticket]:.0f} | média de `ticket_medio` de quem recebe |
| valor de um comprador incremental na fração escolhida | {melhor[valor_por_comprador]:.1f} | ticket dos contatados × margem × compras |

O valor de um comprador incremental muda com a fração, porque o ticket médio de quem recebe
muda. Cada linha das tabelas usa o ticket dos clientes contatados naquela fração.

## Resultado

- Mandar para todos: {todos[incrementais]:,.0f} compradores a mais
  (IC [{todos[inf]:,.0f}; {todos[sup]:,.0f}]), custo de {todos[custo]:,.0f} e lucro incremental
  de {todos[lucro]:,.0f} (IC [{todos[lucro_inf]:,.0f}; {todos[lucro_sup]:,.0f}]).
- Metade do resultado com uma fração do custo: mandando por uplift, {fracao_metade:.0%}
  da base já trazem metade dos compradores incrementais de mandar para todos.
- Com 30% do orçamento: uplift traz {com_30_uplift[incrementais]:,.0f}
  (IC [{com_30_uplift[inf]:,.0f}; {com_30_uplift[sup]:,.0f}]), propensão
  {com_30_propensao[incrementais]:,.0f} e aleatório {com_30_aleatorio[incrementais]:,.0f}.
- Fração escolhida na validação: {melhor[fracao]:.0%} da base por uplift. As frações com lucro
  de validação de pelo menos 90% do melhor vão de {faixa_inf:.0%} a {faixa_sup:.0%}. Dentro dessa
  faixa a validação não separa as frações, então a recomendação é a faixa, não um ponto.
- Lucro no teste nessa fração: {melhor[lucro]:,.0f}
  (IC [{melhor[lucro_inf]:,.0f}; {melhor[lucro_sup]:,.0f}]).
- Diferença para mandar para todos, com as mesmas reamostras nas duas curvas:
  {melhor[lucro_vs_todos]:+,.0f} (IC [{melhor[lucro_vs_todos_inf]:,.0f};
  {melhor[lucro_vs_todos_sup]:,.0f}]). {leitura_da_diferenca}

![orçamento contra compradores incrementais](figuras/orcamento_vs_incrementais.png)

## Tabela por orçamento

`lucro_vs_todos` é o lucro da linha menos o de mandar para todos, com IC 95% por bootstrap
pareado.

{tabela_orcamento}

## Sensibilidade às premissas

Fração escolhida na validação para mandar por uplift, lucro no teste e diferença para mandar
para todos (com IC), variando custo por contato e margem. Onde o IC da diferença cobre zero, o
teste não separa as duas estratégias.

{tabela_sensibilidade}
