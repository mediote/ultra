---
name: deploy
description: Deploy da aplicação Hub de Demandas via Docker ou Azure Container Apps. Use quando o usuário pedir para fazer deploy, configurar Docker, publicar a aplicação, ou resolver problemas de deploy.
---

# Deploy

## Deploy Local (Docker)

```
Progresso:
- [ ] 1. Configurar .env
- [ ] 2. Build e run
- [ ] 3. Validar health check
```

### Passo 1: Configurar `.env`

```bash
cp .env.example .env
# Edite .env com credenciais reais
```

### Passo 2: Build e Run

```bash
# Docker Compose (recomendado)
docker-compose up --build

# Ou manual
docker build -t hubdemandas-agent .
docker run -p 8000:8000 --env-file .env hubdemandas-agent
```

### Passo 3: Validar

```bash
curl http://localhost:8000/health
# Esperado: {"status": "ok"}

# Swagger UI
open http://localhost:8000/docs
```

## Deploy Azure (CI/CD)

Pipeline em `.azuredevops/azure-pipelines.yml`:
1. Build da imagem Docker
2. Push para Azure Container Registry
3. Deploy no Azure Container Apps
4. Variáveis via Variable Groups (ambiente `dev`)

## Variáveis de Ambiente Obrigatórias

```env
# Azure OpenAI (obrigatório)
AZURE_OPENAI_ENDPOINT=https://...
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4.1

# Azure AI Search (obrigatório para RAG)
AZURE_SEARCH_ENDPOINT=https://...
AZURE_SEARCH_API_KEY=...
```

Para lista completa, consulte `.env.example`.

## Troubleshooting

| Problema | Causa | Solução |
|----------|-------|---------|
| Container não inicia | Variáveis faltando | Verifique `.env` vs `.env.example` |
| Health check falha | Porta errada | Confirme `PORT=8000` |
| Auth 401 | Token inválido | `AUTH_ENABLED=false` para dev |
| RAG sem resultados | Índice não existe | Verifique Azure AI Search |

## Dockerfile

- Base: `python:3.12-slim`
- User: `appuser` (non-root)
- Porta: 8000
- Health: `GET /health`
