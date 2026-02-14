---
name: create-agent
description: Cria um novo domínio no agente único do Hub de Demandas. Use quando o usuário pedir para adicionar uma nova capacidade, nova skill, ou expandir cobertura temática.
---

# Criar Novo Domínio (Skill)

## Workflow

Copie este checklist e acompanhe o progresso:

```
Progresso:
- [ ] 1. Criar skill em markdown
- [ ] 2. Atualizar skill_router
- [ ] 3. Registrar tools permitidas
- [ ] 4. Validar fluxo run/stream
```

## Passo 1: Criar Skill

Crie `src/agent/skills/<nome_skill>.md`:

```markdown
# Skill Nome

## Identidade
## Escopo
Temas cobertos e limites.

## Uso de Ferramentas
Quais tools podem ser usadas e quando.

## Restrições
O que nunca fazer (inventar dados, sair do escopo).
```

## Passo 2: Atualizar Skill Router

Em `src/agent/skill_router.py`, adicione keywords e mapeamento:

```python
SKILL_MAP["novo_dominio"] = {
    "keywords": ["palavra1", "palavra2"],
    "tools": ["ragnovo"],
}
```

## Passo 3: Registrar Ferramentas

Em `src/agent/tools/registry.py`, adicione:

```python
TOOL_DEFINITIONS.append({
    "type": "function",
    "function": {
        "name": "ragnovo",
        "description": "...",
        "parameters": {...}
    }
})

SKILL_TO_TOOLS["novo_dominio"] = ["ragnovo"]
```

## Passo 4: Validar

Teste `POST /workflow/run` e `POST /workflow/run/stream` com pergunta do novo domínio.

## Nomes

- Skill: `snake_case`
- Tool: `snake_case`, sem espaços
