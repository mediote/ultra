# Configuracao de Flows

Este projeto usa arquivos YAML em `flows/` para definir como os agentes serao carregados e executados.

## Local dos arquivos

- Todos os arquivos de execucao ficam em `flows/`.
- Exemplos:
  - `flows/group_chat_workflow.yaml`
  - `flows/ssma.yaml`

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
    prompt: prompts/orchestrator.md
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
    prompt: prompts/ssma.md
```

Nesse formato:
- O bloco `workflow` e opcional.
- Com apenas 1 agente e sem `workflow`, o runtime assume `type: single`.
- O agente unico vira o `start_agent` implicitamente.

## Uso na CLI

Voce pode passar caminho completo ou apenas o nome do arquivo em `flows/`.

Exemplos:
- `python3 main.py --config group_chat_workflow.yaml`
- `python3 main.py --config ssma.yaml`
- `python3 devui.py --config group_chat_workflow.yaml`
- `python3 devui.py --config ssma.yaml`
- `python3 devui.py --config group_chat_workflow.yaml --instrumentation`

No `devui.py`, o argumento opcional `--instrumentation` habilita telemetria no DevUI
(`serve(..., instrumentation_enabled=True)`), permitindo visualizar dados em `Traces`.

## Regras de arquitetura relacionadas

- Agentes sao sempre declarativos (YAML), nunca classes Python.
- O binding de RAG por agente e fixo no YAML (`rag_name`, `top_k`).
- O prompt nao escolhe ferramenta nem indice.
