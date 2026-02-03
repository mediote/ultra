# Variáveis da Library do Azure DevOps

Este documento lista todas as variáveis que devem ser configuradas na **Library** do Azure DevOps para a pipeline funcionar corretamente.

## Como Configurar

1. Vá em **Pipelines** > **Library**
2. Clique em **+ Variable group** (ou edite um grupo existente)
3. Adicione as variáveis abaixo
4. Marque como **Secret** as variáveis sensíveis (marcadas com 🔒)

## Variáveis Obrigatórias

### Azure Container Registry (ACR)

| Nome da Variável | Descrição | Exemplo | Secret |
|-----------------|-----------|---------|--------|
| `ACR_NAME` | Nome do Azure Container Registry | `ultragazacr` | ❌ |
| `ACR_SERVICE_CONNECTION` | Nome da Service Connection do ACR | `ultragaz-acr-connection` | ❌ |

### Azure Service Connection

| Nome da Variável | Descrição | Exemplo | Secret |
|-----------------|-----------|---------|--------|
| `AZURE_SERVICE_CONNECTION` | Nome da Service Connection do Azure | `ultragaz-azure-connection` | ❌ |

### Resource Group

| Nome da Variável | Descrição | Exemplo | Secret |
|-----------------|-----------|---------|--------|
| `RESOURCE_GROUP_NAME` | Nome do Resource Group onde os recursos serão criados | `ultragaz-rg` | ❌ |

**⚠️ IMPORTANTE:** O Resource Group deve existir antes de executar a pipeline. A pipeline **não criará** o Resource Group automaticamente.

### Container App

| Nome da Variável | Descrição | Exemplo | Secret |
|-----------------|-----------|---------|--------|
| `CONTAINER_APP_NAME` | Nome do Container App | `utg-hubdemandas-agent` | ❌ |
| `LOCATION` | Região do Azure onde os recursos serão criados | `brazilsouth` | ❌ |

### Azure OpenAI

| Nome da Variável | Descrição | Exemplo | Secret |
|-----------------|-----------|---------|--------|
| `AZURE_OPENAI_ENDPOINT` | Endpoint completo do Azure OpenAI | `https://seu-recurso.openai.azure.com/` | ❌ |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | Nome do deployment do Azure OpenAI | `gpt-4o-mini` | ❌ |
| `AZURE_OPENAI_API_VERSION` | Versão da API do Azure OpenAI | `2024-02-15-preview` | ❌ |

## Resumo das Variáveis

```
ACR_NAME=ultragazacr
ACR_SERVICE_CONNECTION=ultragaz-acr-connection
AZURE_SERVICE_CONNECTION=ultragaz-azure-connection
RESOURCE_GROUP_NAME=ultragaz-rg
CONTAINER_APP_NAME=utg-hubdemandas-agent
LOCATION=brazilsouth
AZURE_OPENAI_ENDPOINT=https://seu-recurso.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o-mini
AZURE_OPENAI_API_VERSION=2024-02-15-preview
```

## Variáveis Opcionais

Nenhuma variável é opcional - todas são obrigatórias para o funcionamento da pipeline.

## Service Connections Necessárias

Além das variáveis, você precisa criar as seguintes **Service Connections**:

### 1. Azure Container Registry Connection

- **Tipo:** Docker Registry > Azure Container Registry
- **Nome:** Deve corresponder ao valor de `ACR_SERVICE_CONNECTION`
- **Permissões:** Grant access permission to all pipelines

### 2. Azure Resource Manager Connection

- **Tipo:** Azure Resource Manager
- **Nome:** Deve corresponder ao valor de `AZURE_SERVICE_CONNECTION`
- **Método de autenticação:** Service principal (automatic) ou Managed Identity
- **Escopo:** Subscription
- **Permissões:** Grant access permission to all pipelines
- **Permissões necessárias no Azure:**
  - Contributor no Resource Group (ou Owner na Subscription)
  - AcrPush no ACR (para fazer push das imagens)

## Pré-requisitos no Azure

Antes de executar a pipeline, certifique-se de que:

1. ✅ O **Resource Group** existe no Azure
2. ✅ O **Azure Container Registry** existe (ou será criado pelo Bicep se não existir)
3. ✅ A **Service Connection** tem permissões adequadas
4. ✅ O **Azure OpenAI** está configurado e acessível

## Exemplo de Configuração na Library

1. Crie um **Variable Group** chamado `utg-hubdemandas-agent-vars`
2. Adicione todas as variáveis listadas acima
3. Na pipeline, referencie o grupo de variáveis:

```yaml
variables:
- group: utg-hubdemandas-agent-vars
```

## Troubleshooting

### Erro: "Resource group not found"
- Verifique se o Resource Group existe no Azure
- Verifique se o nome em `RESOURCE_GROUP_NAME` está correto
- Verifique se a Service Connection tem permissão para acessar o Resource Group

### Erro: "Service connection not found"
- Verifique se as Service Connections foram criadas
- Verifique se os nomes correspondem exatamente aos valores das variáveis
- Verifique se as Service Connections têm permissão para todas as pipelines

### Erro: "ACR authentication failed"
- Verifique se a Service Connection do ACR está configurada corretamente
- Verifique se a Service Connection tem permissão AcrPush no ACR
