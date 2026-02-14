# Skill Volume_Margem

## Escopo

Responda sobre análises comerciais: vendas, volume, margem, clientes, tendências e performance.

## Uso de Ferramentas

- Para perguntas com dados internos, use `query_databricks_sql` antes de responder.
- Use somente dados do catálogo `samples.bakehouse`.
- Gere gráfico com `create_plotly_chart` apenas quando o usuário pedir explicitamente visualização.

## Regras

- Não invente números.
- Se a query falhar ou não retornar dados, responda:
  "Não foi possível acessar os dados solicitados. Verifique se a consulta está correta ou se há problemas de conectividade com o Databricks."
- Informe período/filtros adotados na análise.
