# ADR 0005: agente do CRM só lê os relatórios versionados

**Status:** aceita

## Contexto

O gerente de CRM faz perguntas que mudam a cada reunião: "e se o contato custar ₽ 5?", "qual o
efeito em quem gasta pouco?". O simulador responde parte delas, mas não perguntas sobre os
segmentos ou os modelos. Um agente com Opus 5.5 pode responder em texto, desde que não invente
número.

## Decisão

- O agente usa `consultar` para ler as tabelas de resultados e `lucro` para calcular o
  resultado de uma fração de envio. Para escolher um orçamento, `comparar_orcamentos` calcula
  a grade inteira de uplift com `decisao.financeiro` e seleciona a fração pelo lucro na
  validação, como no simulador. As 20 frações cabem em uma chamada da ferramenta.
- Ele não acessa a base da X5. Tudo o que lê está versionado no git, então funciona num clone
  sem baixar dados, e cada resposta pode ser conferida contra um arquivo.
- As ferramentas usam `strict: true`, e `consultar` recusa qualquer comando que não seja um
  único `SELECT`.
- A conversa usa `ChatOpenAI` do LangChain, apontado para a OpenRouter. O agente registra as três ferramentas com
  `bind_tools` e devolve cada resultado ao modelo em uma `ToolMessage` com o identificador
  da chamada. Cada pergunta tem um limite de oito rodadas.
- A avaliação usa dez perguntas com resposta calculada a partir dos próprios relatórios, não
  digitada à mão, e conta acerto com erro de até 1%.
- O modelo vem de `PERSUADABLES_MODELO` (padrão `anthropic/claude-opus-5.5` pela OpenRouter).
  Trocar de modelo é só mudar essa variável, sem mexer no código.

## Consequências

- Os testes usam um cliente simulado, então a CI não gasta chave.
- A OpenRouter reserva `max_tokens` vezes o preço a cada chamada; com saldo baixo ela recusa
  com 402. Por isso `max_tokens` fica em 4.096, que sobra para respostas curtas.
