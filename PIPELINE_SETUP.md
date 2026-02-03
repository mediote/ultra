# Configuração da Pipeline CI/CD

Este documento descreve como configurar a pipeline de CI/CD para fazer deploy do agente no Azure Container App.

## Pré-requisitos

1. **Azure Container Registry (ACR)**
   - Criar um ACR no Azure
   - Criar uma Service Connection no Azure DevOps apontando para o ACR

2. **Azure Service Connection**
   - Criar uma Service Connection no Azure DevOps com permissões para:
     - Criar/gerenciar Resource Groups
     - Criar/gerenciar Container Apps
     - Fazer deploy de recursos via Bicep

3. **Azure OpenAI**
   - Ter um recurso Azure OpenAI criado
   - Ter o endpoint e deployment name disponíveis

## Variáveis da Pipeline

Configure as seguintes variáveis no Azure DevOps (Pipeline > Edit > Variables):

### Variáveis Obrigatórias

| Nome | Descrição | Exemplo |
|------|-----------|---------|
| `ACR_NAME` | Nome do Azure Container Registry | `ultragazacr` |
| `ACR_SERVICE_CONNECTION` | Nome da Service Connection do ACR | `ultragaz-acr-connection` |
| `AZURE_SERVICE_CONNECTION` | Nome da Service Connection do Azure | `ultragaz-azure-connection` |
| `RESOURCE_GROUP_NAME` | Nome do Resource Group onde será feito o deploy | `ultragaz-rg` |
| `CONTAINER_APP_NAME` | Nome do Container App | `utg-hubdemandas-agent` |
| `LOCATION` | Região do Azure | `brazilsouth` |
| `AZURE_OPENAI_ENDPOINT` | Endpoint do Azure OpenAI | `https://seu-recurso.openai.azure.com/` |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | Nome do deployment do Azure OpenAI | `gpt-4o-mini` |
| `AZURE_OPENAI_API_VERSION` | Versão da API do Azure OpenAI | `2024-02-15-preview` |

### Variáveis Opcionais

| Nome | Descrição | Padrão |
|------|-----------|-------|
| `vmImageName` | Imagem da VM para o pipeline | `ubuntu-latest` |

## Service Connections

### 1. Azure Container Registry Connection

1. Vá em **Project Settings** > **Service connections**
2. Clique em **New service connection**
3. Selecione **Docker Registry** > **Azure Container Registry**
4. Configure:
   - **Azure subscription**: Selecione sua subscription
   - **Azure container registry**: Selecione seu ACR
   - **Service connection name**: `ultragaz-acr-connection` (ou o nome que preferir)
   - **Grant access permission to all pipelines**: Marque esta opção

### 2. Azure Resource Manager Connection

1. Vá em **Project Settings** > **Service connections**
2. Clique em **New service connection**
3. Selecione **Azure Resource Manager**
4. Configure:
   - **Authentication method**: Service principal (automatic) ou Managed Identity
   - **Scope level**: Subscription
   - **Subscription**: Selecione sua subscription
   - **Resource group**: Deixe em branco ou selecione um específico
   - **Service connection name**: `ultragaz-azure-connection` (ou o nome que preferir)
   - **Grant access permission to all pipelines**: Marque esta opção

## Configuração do Ambiente

1. Vá em **Pipelines** > **Environments**
2. Crie um novo ambiente chamado `production`
3. Adicione um approval se necessário (opcional)

## Como Usar

1. **Primeira execução:**
   - Faça commit e push do código para a branch `main` ou `develop`
   - A pipeline será executada automaticamente

2. **Execução manual:**
   - Vá em **Pipelines** > Selecione sua pipeline
   - Clique em **Run pipeline**
   - Selecione a branch e clique em **Run**

## Estrutura da Pipeline

A pipeline possui 2 estágios:

### Stage 1: Build
- Faz build da imagem Docker
- Faz push da imagem para o Azure Container Registry
- Tag da imagem: `{BuildId}` e `latest`

### Stage 2: Deploy
- Faz login no Azure
- Verifica/cria o Resource Group
- Faz deploy usando o arquivo Bicep (`deploy/azure-container-app.bicep`)
- Obtém a URL do Container App
- Executa health check

## Troubleshooting

### Erro: "Could not find service connection"
- Verifique se as Service Connections foram criadas corretamente
- Verifique se os nomes das variáveis `ACR_SERVICE_CONNECTION` e `AZURE_SERVICE_CONNECTION` correspondem aos nomes das Service Connections

### Erro: "Resource group not found"
- Verifique se a variável `RESOURCE_GROUP_NAME` está configurada corretamente
- A pipeline tentará criar o Resource Group se ele não existir

### Erro: "Container registry authentication failed"
- Verifique se a Service Connection do ACR tem as permissões corretas
- Verifique se o ACR está acessível da subscription configurada

### Erro no deploy do Bicep
- Verifique se todas as variáveis obrigatórias estão configuradas
- Verifique os logs do Azure CLI na pipeline para mais detalhes

## Monitoramento

Após o deploy, você pode monitorar o Container App:

```bash
# Ver status
az containerapp show --name <CONTAINER_APP_NAME> --resource-group <RESOURCE_GROUP_NAME>

# Ver logs
az containerapp logs show --name <CONTAINER_APP_NAME> --resource-group <RESOURCE_GROUP_NAME> --follow

# Ver métricas
az containerapp show --name <CONTAINER_APP_NAME> --resource-group <RESOURCE_GROUP_NAME> --query properties.configuration.ingress.fqdn
```

## Segurança

- **Nunca** commite variáveis sensíveis no código
- Use **Azure Key Vault** para armazenar secrets se necessário
- Configure as variáveis como **secret** no Azure DevOps quando apropriado
- Use **Managed Identity** quando possível em vez de Service Principals
