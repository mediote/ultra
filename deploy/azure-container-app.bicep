@description('Nome do Container App')
param resourceName string = 'ultragaz-orchestration-agent'

@description('Localização dos recursos')
param location string = resourceGroup().location

@description('Imagem Docker do container')
param containerImage string = 'ultragaz/orchestration-agent:latest'

@description('Porta do container')
param containerPort int = 8000

@description('Nome do Azure OpenAI endpoint')
param openaiEndpoint string

@description('Nome do deployment do Azure OpenAI')
param openaiDeploymentName string = 'gpt-4o-mini'

@description('Versão da API do Azure OpenAI')
param openaiApiVersion string = '2024-02-15-preview'

@description('ID do Container App Environment existente')
param containerAppEnvironmentId string

// Container App - atualiza o existente (se não existir, será criado)
resource containerApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: resourceName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    managedEnvironmentId: containerAppEnvironmentId
    configuration: {
      ingress: {
        external: true
        targetPort: containerPort
        allowInsecure: false
      }
      registries: []
    }
    template: {
      containers: [
        {
          name: 'agent'
          image: containerImage
          env: [
            {
              name: 'AZURE_OPENAI_ENDPOINT'
              value: openaiEndpoint
            }
            {
              name: 'AZURE_OPENAI_DEPLOYMENT_NAME'
              value: openaiDeploymentName
            }
            {
              name: 'AZURE_OPENAI_API_VERSION'
              value: openaiApiVersion
            }
            {
              name: 'API_HOST'
              value: '0.0.0.0'
            }
            {
              name: 'API_PORT'
              value: string(containerPort)
            }
          ]
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 10
      }
    }
  }
}

// Outputs
output containerAppName string = containerApp.name
output containerAppUrl string = 'https://${containerApp.properties.configuration.ingress.fqdn}'
