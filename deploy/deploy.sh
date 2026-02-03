#!/bin/bash

# Script de deploy para Azure Container Apps
# Uso: ./deploy/deploy.sh <resource-group> <container-image>

set -e

RESOURCE_GROUP=${1:-"ultragaz-rg"}
CONTAINER_IMAGE=${2:-"ultragaz/orchestration-agent:latest"}
LOCATION=${3:-"brazilsouth"}
RESOURCE_NAME="ultragaz-orchestration-agent"

echo "=========================================="
echo "Deploy Ultragaz Orchestration Agent"
echo "=========================================="
echo "Resource Group: $RESOURCE_GROUP"
echo "Container Image: $CONTAINER_IMAGE"
echo "Location: $LOCATION"
echo "=========================================="

# Verifica se o resource group existe
if ! az group show --name "$RESOURCE_GROUP" &>/dev/null; then
    echo "Criando resource group: $RESOURCE_GROUP"
    az group create --name "$RESOURCE_GROUP" --location "$LOCATION"
fi

# Solicita informações do Azure OpenAI
read -p "Digite o endpoint do Azure OpenAI: " OPENAI_ENDPOINT
read -p "Digite o nome do deployment do Azure OpenAI [gpt-4o-mini]: " OPENAI_DEPLOYMENT
OPENAI_DEPLOYMENT=${OPENAI_DEPLOYMENT:-"gpt-4o-mini"}

# Faz o deploy usando Bicep
echo "Fazendo deploy do Container App..."
az deployment group create \
    --resource-group "$RESOURCE_GROUP" \
    --template-file deploy/azure-container-app.bicep \
    --parameters \
        resourceName="$RESOURCE_NAME" \
        location="$LOCATION" \
        containerImage="$CONTAINER_IMAGE" \
        openaiEndpoint="$OPENAI_ENDPOINT" \
        openaiDeploymentName="$OPENAI_DEPLOYMENT"

echo ""
echo "=========================================="
echo "Deploy concluído!"
echo "=========================================="
echo "Para verificar o status:"
echo "  az containerapp show --name $RESOURCE_NAME --resource-group $RESOURCE_GROUP"
echo ""
echo "Para ver os logs:"
echo "  az containerapp logs show --name $RESOURCE_NAME --resource-group $RESOURCE_GROUP --follow"
echo ""
