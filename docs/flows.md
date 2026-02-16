# Configuracao de Flows

Este projeto usa arquivos YAML em `src/flows/` para definir como os agentes sao carregados e executados.

## Local dos arquivos

- Todos os arquivos de execucao ficam em `src/flows/`.
- Exemplos:
  - `src/flows/group_chat_workflow.yaml`
  - `src/flows/ssma.yaml`

## Formatos suportados

### 1) Workflow + agents (multi-agente)

Use quando a execucao envolver orquestracao entre varios agentes.

```yaml
workflow:
  name: HubWorkflow
  type: groupchat
  max_rounds: 10
  start_agent: Agent_Orquestrador

agents:
  - nome: Agent_Orquestrador
    descricao: Agente de triagem que direciona perguntas ao especialista mais adequado.
    tools: []
    prompt: prompts/hubdemandas/orchestrator.md
```

Campos importantes:
- `workflow.type`: tipo de execucao (`groupchat | single`)
- `workflow.start_agent`: agente inicial
- `agents`: definicao declarativa dos agentes

### 2) Agents-only (agente unico)

Use quando houver apenas um agente e sem orquestracao de workflow.

```yaml
agents:
  - nome: Agente_SSMA
    descricao: Especialista em Seguranca, Saude e Meio Ambiente.
    tools:
      - rag:
          rag_name: ragssma
          top_k: 5
    prompt: prompts/hubdemandas/ssma.md
```

Nesse formato:
- O bloco `workflow` e opcional.
- Com apenas 1 agente e sem `workflow`, o runtime assume `type: single`.
- O agente unico vira o `start_agent` implicitamente.

## Execucao via FastAPI

A API e iniciada por `src/main.py` e usa `AGENT_CONFIG` para selecionar o YAML:

- `AGENT_CONFIG=group_chat_workflow.yaml uvicorn src.main:app --host 0.0.0.0 --port 8000`
- `AGENT_CONFIG=ssma.yaml uvicorn src.main:app --host 0.0.0.0 --port 8000`

Se `AGENT_CONFIG` nao for informado, o padrao e `group_chat_workflow.yaml`.

Em modo API conversacional, a config do flow e fixa por instancia do servico
(definida no startup) e **nao** e recebida por request.

Rotas principais:
- `GET /`
- `GET /health`
- `POST /workflow/run`
- `POST /workflow/run/stream`

### Eventos SSE de `POST /workflow/run/stream`

A rota stream envia eventos `text/event-stream` no contrato esperado pelo frontend:

- `chunk`: texto incremental (`{"text":"..."}`)
- `thread_id`: id da conversa (`{"thread_id":"..."}`)
- `author`: agente final que respondeu (`{"author_name":"..."}`), quando disponivel
- `annotations`: citacoes em lista (`{"annotations":[...]}`), quando houver
- `usage`: tokens no formato publico (`{"prompt_tokens":n,"completion_tokens":n,"total_tokens":n}`), quando houver
- `error`: erro de execucao (`{"message":"..."}`), quando ocorrer
- `done`: finalizacao do stream (`{}`)

## Uso na CLI e DevUI

Voce pode passar caminho completo ou apenas o nome do arquivo em `src/flows/`.

Exemplos:
- `PYTHONPATH=src python src/utils/agent_cli.py --config group_chat_workflow.yaml`
- `PYTHONPATH=src python src/utils/agent_cli.py --config ssma.yaml`
- `PYTHONPATH=src python src/utils/devui.py --config group_chat_workflow.yaml`
- `PYTHONPATH=src python src/utils/devui.py --config ssma.yaml`
- `PYTHONPATH=src python src/utils/devui.py --config group_chat_workflow.yaml --instrumentation`

No `src/utils/devui.py`, o argumento opcional `--instrumentation` habilita telemetria no DevUI
(`serve(..., instrumentation_enabled=True)`), permitindo visualizar dados em `Traces`.

## Regras de arquitetura relacionadas

- Agentes sao sempre declarativos (YAML), nunca classes Python.
- O binding de RAG por agente e fixo no YAML (`rag_name`, `top_k`).
- O prompt nao escolhe ferramenta nem indice.
- A camada FastAPI em `src/routes/workflow.py` apenas adapta HTTP para a logica existente em `src/services/`.
