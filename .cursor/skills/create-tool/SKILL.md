---
name: create-tool
description: Cria uma nova tool para o agente único do Hub de Demandas. Use quando o usuário pedir integração externa, nova capacidade de function calling, ou conexão com serviços.
---

# Criar Nova Tool

## Workflow

```
Progresso:
- [ ] 1. Criar arquivo da tool
- [ ] 2. Implementar função Python pura
- [ ] 3. Registrar em TOOL_DEFINITIONS
- [ ] 4. Testar via DevUI
```

## Passo 1: Criar Arquivo

Crie `src/agent/tools/<nome_tool>.py`.

## Passo 2: Implementar

Template base:

```python
"""
Tool: [Nome] - [Descrição breve]
"""

import logging
from contextvars import ContextVar
from typing import Optional

from src.core.settings import get_settings

logger = logging.getLogger(__name__)

# ContextVar para coletar resultados (async-safe)
tool_results_var: ContextVar[list] = ContextVar("tool_results", default=[])

def minha_tool(parametro: str) -> dict:
    """Descrição clara da tool para o agente.

    Args:
        parametro: O que este parâmetro representa
    """
    settings = get_settings()

    try:
        # Implementação
        resultado = fazer_algo(parametro)

        # Armazena no ContextVar para uso posterior
        results = tool_results_var.get([])
        results.append(resultado)
        tool_results_var.set(results)

        return {"success": True, "data": resultado}

    except Exception as e:
        logger.error("Erro na tool: %s", e)
        return {"success": False, "error": str(e)}
```

## Regras Importantes

1. **ContextVar obrigatório** para estado - nunca use globais mutáveis
2. **Retorne JSON serializável**
3. **Registrar schema** em `TOOL_DEFINITIONS`
4. **Trate erros** - retorne mensagem legível, não stacktrace
5. **Async** para qualquer I/O (HTTP, DB, filesystem)
6. **Settings** via `get_settings()`, nunca hardcode credenciais

## Passo 3: Registrar no Runtime

Em `src/agent/tools/registry.py`:

```python
from src.agent.tools.nome_tool import minha_tool

TOOL_DEFINITIONS.append({
    "type": "function",
    "function": {
        "name": "minha_tool",
        "description": "...",
        "parameters": {...},
    },
})
```

## Passo 4: Testar

```bash
python -m src.utils.run_devui
```

Ou via Swagger UI: `http://localhost:8000/docs`
