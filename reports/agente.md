# Agente de perguntas do CRM

Gerado por `persuadables avaliar-agente`. Modelo: `nvidia/nemotron-3-ultra-550b-a55b:free`.

O agente lê as tabelas com `consultar` e calcula o lucro de uma fração com `lucro`.
Com `comparar_orcamentos`, avalia toda a grade de envio por uplift e escolhe a fração de
maior lucro na validação. As respostas
certas vêm dos próprios relatórios, e uma resposta conta como acerto quando erra no máximo
1%.

**10 de 10 acertos**, com 35,588 tokens no total (cerca de US$ 0.00).

| pergunta | esperado | resposta | acertou |
|---|---|---|---|
| Qual foi o efeito médio da campanha na taxa de compra, em pontos percentuais? | 3.3231 | 3.3231 | True |
| Quantos compradores a mais a campanha gerou entre os clientes tratados? | 3,322.45 | 3,322.45 | True |
| Qual o efeito da campanha, em p.p., no decil de clientes que menos gastavam antes? | 7.2164 | 7.2164 | True |
| Qual a AUUC do S-learner no conjunto de teste? | 0.0171 | 0.0171 | True |
| Qual a mediana de idade dos 20% de clientes com maior uplift previsto? | 58 | 58 | True |
| Quantos compradores a mais teremos mandando por uplift para 20% da base? | 2,859.08 | 2,859.08 | True |
| Qual o lucro incremental de mandar por uplift para 15% da base, com contato a 3 rublos e margem de 20%? | 89,558.56 | 89,558.56 | True |
| Com contato a 5 rublos e margem de 25%, qual o lucro de mandar por propensão para 30% da base? | -201,900.76 | -201,900.76 | True |
| Qual o lucro de mandar a campanha para a base inteira com contato a 6 rublos e margem de 20%? | -539,593.07 | -539,593.07 | True |
| Com contato a 6 rublos e margem de 20%, qual porcentagem da base devemos contatar por uplift, escolhendo a fração de maior lucro_validacao? Responda em %. | 15 | 15 | True |
