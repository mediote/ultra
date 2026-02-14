---
name: debug-workflow
description: Diagnostica e corrige problemas no agente único. Use quando houver erro no streaming, skill não aplicada, tool não retorna resultados, ou comportamento inesperado.
---

# Debug de Workflow (Agente Único)

## Problemas Comuns e Soluções

### 1. Skill Não É Aplicada

**Sintoma**: Pergunta relevante não usa a skill esperada (ex: pergunta sobre EPI não busca RAG).

**Diagnóstico**:
1. Leia `src/agent/skill_router.py`
2. Verifique se há keywords para o domínio em `SKILL_MAP`
3. A mensagem do usuário contém alguma keyword?

**Correção**: Adicione keywords em `SKILL_MAP` para o domínio:

```python
SKILL_MAP["ssma"] = {
    "keywords": ["epi", "segurança", "acidente", ...],
    "tools": ["ragssma"],
}
```

### 2. Tool Não Retorna Resultados

**Sintoma**: Agente responde sem dados ou diz que não encontrou informação.

**Diagnóstico**:
1. Verifique `src/agent/tools/registry.py` - a tool está em `SKILL_TO_TOOLS`?
2. Para RAG: verifique `src/agent/tools/search.py` - índice em `INDEX_BY_TOOL_NAME`?
3. Para Databricks: verifique conexão e permissões
4. Confira logs: `logger.error` nas tools

### 3. Erro no Streaming SSE

**Sintoma**: Stream para no meio ou retorna erro.

**Diagnóstico**:
1. Leia `src/agent/agent.py` - método `stream()`
2. Verifique tratamento de exceções em `event_generator()` em `src/routes/agent_workflow.py`
3. Confira se ContextVar está sendo resetado entre requests (`clear_search_results`, `clear_plotly_html`)

### 4. Function Calling Não Executa

**Sintoma**: Agente não chama tools ou retorna erro ao chamar.

**Diagnóstico**:
1. Verifique `TOOL_DEFINITIONS` em `src/agent/tools/registry.py`
2. Confirme que `get_tools_for_skills()` retorna as tools corretas
3. Verifique `execute_tool_call()` - o nome da tool e os argumentos estão corretos?

### 5. Resposta Vazia ou Genérica

**Sintoma**: Agente responde "não encontrei" mesmo com dados disponíveis.

**Diagnóstico**:
1. Verifique o skill em `src/agent/skills/<dominio>.md` - instruções de uso da tool
2. Verifique `rules/base.md` - restrições muito rígidas?
3. Logs do Azure OpenAI - a tool foi chamada e retornou dados?

## Checklist de Debug

```
- [ ] Logs de erro no terminal?
- [ ] Skill router classifica corretamente? (keywords em SKILL_MAP)
- [ ] Tools vinculadas à skill em SKILL_TO_TOOLS?
- [ ] ContextVar resetado entre requests?
- [ ] Índice RAG existe no Azure AI Search?
- [ ] Databricks configurado (se volume_margem)?
```
