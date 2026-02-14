---
name: add-rag-index
description: Adiciona um novo índice RAG do Azure AI Search ao projeto. Use quando o usuário pedir para adicionar base de conhecimento, conectar índice de busca, configurar RAG para novo agente, ou integrar documentos.
---

# Adicionar Índice RAG

## Workflow

```
Progresso:
- [ ] 1. Criar search tool para o índice
- [ ] 2. Vincular tool ao agente
- [ ] 3. Atualizar prompt do agente
- [ ] 4. Testar busca
```

## Passo 1: Criar Search Tool

Em `src/agent/tools/search.py`, adicione o alias:

```python
INDEX_BY_TOOL_NAME["ragnovo"] = "ragnovo"
```

## Passo 2: Vincular ao Agente

Em `src/agent/tools/registry.py`:

```python
TOOL_DEFINITIONS.append({
    "type": "function",
    "function": {
        "name": "ragnovo",
        "description": "Busca na base de conhecimento de [domínio]",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "top_k": {"type": "integer"}},
            "required": ["query"],
        },
    },
})

SKILL_TO_TOOLS["novo_dominio"] = ["ragnovo"]
```

## Passo 3: Atualizar Prompt

No skill markdown (`src/agent/skills/novo_dominio.md`), adicione instruções de uso:

```markdown
## Ferramentas
Você tem acesso à ferramenta `search_novo` para consultar a base de conhecimento.
SEMPRE consulte a base antes de responder perguntas sobre [domínio].
Use os resultados como referência e cite as fontes.
```

## Passo 4: Testar

Verifique que o índice existe no Azure AI Search:
- Endpoint: `AZURE_SEARCH_ENDPOINT`
- O índice deve ter campos `title` e `content`

## Índices Existentes

| Índice | Agente | Domínio |
|--------|--------|---------|
| ragssma | Agente_SSMA | Segurança e saúde |
| ragsustentabilidade | Agente_ESG | Sustentabilidade |
| ragjuridico | Agente_Juridico | Jurídico |
| raggmo | Agente_GMO | Mudanças organizacionais |

## Configuração Azure AI Search

- Endpoint: variável `AZURE_SEARCH_ENDPOINT`
- API Key: variável `AZURE_SEARCH_API_KEY`
- Top K: variável `AZURE_SEARCH_TOP_K` (default: 5)
