# Mudanças no Persuadables

## Simulador e uso local

- O simulador Streamlit permite alternar entre a campanha real da X5 RetailHero e a amostra
  sintética. O painel identifica a base ativa e mostra a quantidade de clientes analisados.
  Commit `10680c0`.
- Os comandos `perguntar` e `avaliar-agente` respeitam a opção `--amostra`. A avaliação
  sintética grava os resultados em `data/amostra/reports/`. Commit `37a7791`.
- O pacote Python inclui as consultas SQL. A CI instala o pacote gerado e executa o pipeline
  da amostra fora do diretório do repositório. Commit `647efd9`.

## Agente de CRM

- A avaliação com ticket calculado por fração teve 9 acertos em 10. A pergunta sobre o melhor
  orçamento ficou sem resposta após oito rodadas. Commit `97b1e43`.
- A ferramenta `comparar_orcamentos` calcula o lucro na validação para as 20 frações de envio
  por uplift em uma chamada. Na avaliação seguinte, o agente acertou as dez perguntas. Com
  custo de ₽ 6 por contato e margem de 20%, recomendou enviar a campanha para 15% da base.
  Commit `9048d9b`. [Relatório completo](../reports/agente.md)
- A integração com LangChain passou a usar `ChatAnthropic` para registrar as ferramentas
  `consultar`, `lucro` e `comparar_orcamentos` e devolver seus resultados ao modelo.
  Commit `7f97039`. [Decisão de arquitetura](adr/0005-agente-do-crm.md)
- O agente trocou `ChatAnthropic` por `ChatOpenAI` do LangChain, apontado para a OpenRouter.
  O projeto não usa mais nenhuma biblioteca da Anthropic, e trocar de modelo é só mudar
  `PERSUADABLES_MODELO`. Commit `3f66677`.

## Verificação

- Os 169 testes passaram após a migração para LangChain. Ruff também passou.
- Na rodada com LangChain e a API real, o Nemotron 3 Ultra acertou as duas primeiras
  perguntas. A OpenRouter interrompeu a terceira com HTTP 429 após o esgotamento da cota
  diária gratuita. Faltam oito respostas para concluir a avaliação dessa versão.
  [Resultado parcial](../reports/60_agente/avaliacao_langchain_parcial.csv)
