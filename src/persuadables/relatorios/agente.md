# Agente de perguntas do CRM

Gerado por `persuadables avaliar-agente`. Modelo: `{modelo}`.

O agente lê as tabelas com `consultar` e calcula o lucro de uma fração com `lucro`.
Com `comparar_orcamentos`, avalia toda a grade de envio por uplift e escolhe a fração de
maior lucro na validação. As respostas
certas vêm dos próprios relatórios, e uma resposta conta como acerto quando erra no máximo
{tolerancia:.0%}.

**{acertos} de {total} acertos**, com {tokens:,} tokens no total (cerca de US$ {custo:.2f}).

{tabela}
