# Hub de Demandas - Agent

Sistema de agentes especializados com supervisor orquestrador utilizando Microsoft Agent Framework e Azure OpenAI Responses API para respostas baseadas em RAG.

## 📋 Índice

- [Visão Geral](#visão-geral)
- [Instalação](#instalação)
- [Configuração](#configuração)
- [Uso](#uso)
- [API e Documentação](#api-e-documentação)
- [Agentes](#agentes)
- [Desenvolvimento](#desenvolvimento)
- [Deploy](#deploy)

## 🎯 Visão Geral

Sistema de orquestração de agentes especializados que respondem perguntas sobre diferentes áreas da Ultragaz:

- **Supervisor**: Orquestrador que roteia perguntas para agentes especializados
- **Agentes com RAG**: SSMA, ESG, Jurídico e GMO consultam base de conhecimento corporativa
- **Agentes Especializados**: SNOW para processos de TI

**Tecnologias:**
- Microsoft Agent Framework
- Azure OpenAI Responses API
- Azure AI Search (RAG)
- FastAPI

## 📦 Instalação

### Pré-requisitos

- Python 3.10+ ou Docker 20.10+
- Azure OpenAI com Responses API
- Azure AI Search (para agentes SSMA, ESG, Jurídico e GMO)

### Instalação

**Python:**
```bash
git clone <repository-url>
cd utg-hubdemandas-agent
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt  # Produção
# Ou para desenvolvimento:
pip install -r requirements-dev.txt  # Inclui dependências de dev
cp .env.example .env
```

**Docker (Recomendado):**
```bash
git clone <repository-url>
cd utg-hubdemandas-agent
cp .env.example .env
docker-compose up
```

## ⚙️ Configuração

Configure o arquivo `.env` com suas credenciais:

```env
# Azure OpenAI
AZURE_OPENAI_ENDPOINT=https://seu-recurso.openai.azure.com/
AZURE_OPENAI_API_KEY=sua-chave-api
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4.1
AZURE_OPENAI_API_VERSION=preview

# Azure AI Search
AZURE_SEARCH_ENDPOINT=https://seu-recurso.search.windows.net
AZURE_SEARCH_API_KEY=sua-chave-api
AZURE_SEARCH_TOP_K=5
```

**Nota:** Os índices específicos de cada agente estão configurados diretamente no código.

## 🚀 Uso

**Executar API:**
```bash
# Python
uvicorn src.main:app --reload --port 8000

# Docker
docker-compose up
```

**DevUI (Interface de Teste):**
```bash
python run_devui.py
# Acesse http://localhost:8081
```

A API estará disponível em `http://localhost:8000`

## 📡 API e Documentação

### Swagger UI

**Documentação completa da API:** `http://localhost:8000/docs`

O Swagger inclui documentação completa, exemplos e testes interativos de todos os endpoints.

### Endpoints Principais

- `POST /workflow/run` - Executa workflow
- `POST /workflow/run/stream` - Executa workflow com streaming (SSE)
- `GET /workflow/info` - Informações do workflow
- `GET /agent` - Lista agentes disponíveis
- `GET /agent/{agent_name}` - Informações de um agente
- `GET /health` - Health check

## 🤖 Agentes

| Agente | Função | RAG |
|--------|--------|-----|
| **Supervisor** | Orquestrador que roteia perguntas | ❌ |
| **SSMA** | Segurança, Saúde e Meio Ambiente | ✅ |
| **ESG** | Sustentabilidade e Governança | ✅ |
| **Jurídico** | Questões legais e contratuais | ✅ |
| **SNOW** | ServiceNow e processos de TI | ❌ |
| **GMO** | Gestão de Mudanças Organizacionais | ✅ |

### Comportamento dos Agentes com RAG

- ✅ Sempre consultam a base de conhecimento antes de responder
- ✅ Avaliam se o conteúdo responde diretamente à pergunta
- ✅ Informam quando não têm informações suficientes
- ❌ Nunca usam conhecimento pré-treinado ou informações parciais

## 💻 Desenvolvimento

### Estrutura

```
src/
├── core/          # Configurações
├── prompts/       # Prompts dos agentes (.md)
├── routes/        # Rotas FastAPI
├── services/      # Lógica de negócio
├── schemas/       # Schemas Pydantic
├── tools/         # Tools dos agentes (RAG)
└── main.py        # Aplicação FastAPI
```

### Comandos Úteis

```bash
# Instalar dependências de produção
pip install -r requirements.txt

# Instalar dependências de desenvolvimento (inclui produção + dev tools)
pip install -r requirements-dev.txt

# Executar em desenvolvimento
uvicorn src.main:app --reload

# Verificar qualidade do código
pylint src/ --rcfile=.pylintrc

# Docker
docker-compose up --build
docker-compose logs -f
```

### Editar Prompts

Os prompts estão em `src/prompts/*.md`. Edite diretamente para modificar o comportamento dos agentes.

### Adicionar Novo Agente

1. Crie o prompt em `src/prompts/nome_agente.md`
2. Adicione função em `src/services/agent_service.py`
3. Registre no workflow em `src/services/workflow_service.py`

## 🚢 Deploy

**Azure Container Apps:**
- Pipeline CI/CD: `.azuredevops/azure-pipelines.yml`
- Configure variáveis via Azure DevOps Variable Groups (`dev`)

**Build Docker:**
```bash
docker build -t utg-hubdemandas-agent .
docker run -d -p 8000:8000 --env-file .env utg-hubdemandas-agent
```

## 🔧 Troubleshooting

**Docker não inicia:**
- Verifique se `.env` existe e está configurado
- Verifique se porta 8000 está livre: `lsof -i :8000`

**Erro de conexão Azure:**
- Verifique credenciais no `.env`
- Verifique acessibilidade do endpoint

**Health check falha:**
- Aguarde alguns segundos após iniciar
- Verifique logs: `docker-compose logs`
