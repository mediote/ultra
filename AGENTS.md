# Hub de Demandas - Agent

Sistema de agente único com Azure OpenAI SDK, Rules + Skills dinâmicas e Tools com function calling.

## Stack

- **Runtime**: Python 3.12, FastAPI, Uvicorn
- **AI**: Azure OpenAI SDK (AsyncAzureOpenAI)
- **RAG**: Azure AI Search (lexical search)
- **Dados**: Databricks SQL Warehouse, Plotly
- **Auth**: API Key + JWT Entra ID
- **Infra**: Docker, Azure Container Apps, Azure DevOps

## Estrutura

```
.cursor/
├── rules/                    # Regras do projeto (auto-aplicadas)
│   ├── project-overview.mdc  # Visão geral (always apply)
│   ├── python-fastapi.mdc    # Padrões Python/FastAPI
│   ├── maf-agents.mdc        # Agente único (runtime, skill router)
│   ├── tools-development.mdc # Desenvolvimento de tools
│   ├── prompts-guidelines.mdc# Diretrizes de prompts
│   ├── security-auth.mdc     # Segurança e auth
│   └── deployment.mdc        # Deploy e Docker
└── skills/                   # Skills reutilizáveis
    ├── create-agent/         # Criar novo domínio (skill)
    ├── create-tool/          # Criar nova tool
    ├── add-rag-index/        # Adicionar índice RAG
    ├── debug-workflow/       # Diagnosticar problemas
    └── deploy/               # Deploy da aplicação

src/
├── core/                     # Settings, Auth
├── agent/                    # Runtime do agente único
│   ├── rules/                # Prompt base
│   ├── skills/               # Skills por domínio
│   ├── tools/                # Ferramentas OpenAI function-calling
│   ├── client.py             # AsyncAzureOpenAI factory
│   ├── skill_router.py       # Classificador por keywords
│   └── agent.py              # AgentRuntime
├── routes/                   # FastAPI routers
├── schemas/                  # Pydantic models
└── utils/                    # Helpers
```

## Domínios (Skills)

| Skill | Função | Tools |
|-------|--------|-------|
| general | Saudações, capacidades | - |
| ssma | Segurança e saúde | ragssma |
| esg | Sustentabilidade | ragsustentabilidade |
| juridico | Legal | ragjuridico |
| snow | ServiceNow, TI | - |
| gmo | Mudanças org. | raggmo |
| volume_margem | Inteligência comercial | query_databricks_sql, create_plotly_chart |

## Comandos

```bash
# API local
uvicorn src.main:app --reload --port 8000

# Docker
docker-compose up --build
```

## Skills Disponíveis

| Skill | Quando usar |
|-------|-------------|
| `create-agent` | Adicionar novo domínio (skill) |
| `create-tool` | Criar ferramenta para o agente |
| `add-rag-index` | Conectar novo índice Azure AI Search |
| `debug-workflow` | Diagnosticar erros, problemas de skill/tool |
| `deploy` | Deploy via Docker ou Azure |

## Rules Aplicadas

| Rule | Escopo | Quando aplica |
|------|--------|---------------|
| `project-overview` | Global | Sempre |
| `python-fastapi` | `src/**/*.py` | Editando Python |
| `maf-agents` | `src/agent/**/*` | Editando runtime/skills |
| `tools-development` | `src/agent/tools/**/*.py` | Editando tools |
| `prompts-guidelines` | `src/agent/{rules,skills}/**/*.md` | Editando prompts |
| `security-auth` | `src/core/**/*.py` | Editando auth/config |
| `deployment` | Docker/CI files | Editando deploy |
