@description('Nome do recurso')
param resourceName string = 'ultragaz-orchestration-agent'

@description('Localização dos recursos')
param location string = resourceGroup().location

@description('Nome do ambiente')
param environmentName string = 'production'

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

@description('Nome do Azure Container Registry')
param acrName string = ''

// Azure Container Registry
resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-01-01-preview' = if (acrName != '') {
  name: acrName
  location: location
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: false
  }
}

// Log Analytics Workspace
resource logAnalyticsWorkspace 'Microsoft.OperationalInsights/workspaces@2021-06-01' = {
  name: '${resourceName}-logs'
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
  }
}

// Container App Environment
resource containerAppEnv 'Microsoft.App/managedEnvironments@2023-05-01' = {
  name: '${resourceName}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalyticsWorkspace.properties.customerId
        sharedKey: logAnalyticsWorkspace.listKeys().primarySharedKey
      }
    }
  }
}

// Container App
resource containerApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: resourceName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    managedEnvironmentId: containerAppEnv.id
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
output acrName string = acrName != '' ? containerRegistry.name : ''
output acrLoginServer string = acrName != '' ? containerRegistry.properties.loginServer : ''
