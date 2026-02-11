# Autenticação da API

A API suporta dois métodos de autenticação para proteger os endpoints:

1. **API Key** - Para autenticação de serviços/aplicações
2. **JWT Bearer Token** - Para autenticação de usuários via Entra ID (Microsoft Identity Platform)

## Configuração

### Variáveis de Ambiente

Adicione as seguintes variáveis ao seu `.env` ou configure no Azure Container Apps:

#### Autenticação Básica
```bash
# Habilita/desabilita autenticação (padrão: true)
AUTH_ENABLED=true

# API Key para autenticação de serviços
API_KEY=sua-chave-api-secreta-aqui
```

#### Entra ID (Microsoft Identity Platform)
```bash
# Tenant ID do Azure AD
ENTRA_TENANT_ID=seu-tenant-id

# Client ID da aplicação registrada no Entra ID
ENTRA_CLIENT_ID=seu-client-id

# Audience esperado no token JWT (geralmente api://seu-client-id)
ENTRA_AUDIENCE=api://seu-client-id
```

## Métodos de Autenticação

### 1. API Key (Recomendado para Serviços)

Envie a API Key no header `X-API-Key`:

```bash
curl -X POST "https://sua-api.azurecontainerapps.io/workflow/run" \
  -H "X-API-Key: sua-chave-api-secreta-aqui" \
  -H "Content-Type: application/json" \
  -d '{"message": "Olá"}'
```

**Uso recomendado:**
- Autenticação de serviços/aplicações
- Integrações entre sistemas
- Acesso programático

### 2. JWT Bearer Token (Recomendado para Usuários)

Obtenha um token do Entra ID e envie no header `Authorization`:

```bash
# Obter token (exemplo usando Azure CLI)
TOKEN=$(az account get-access-token --resource api://seu-client-id --query accessToken -o tsv)

curl -X POST "https://sua-api.azurecontainerapps.io/workflow/run" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Olá"}'
```

**Uso recomendado:**
- Autenticação de usuários
- Acesso via aplicações web/mobile
- Integração com Microsoft 365

## Configuração no Azure Container Apps

### Opção 1: Variáveis de Ambiente no Portal

1. Acesse seu Container App no Azure Portal
2. Vá em **Settings** > **Environment variables**
3. Adicione as variáveis necessárias:
   - `AUTH_ENABLED=true`
   - `API_KEY=<sua-chave-secreta>`
   - `ENTRA_TENANT_ID=<tenant-id>`
   - `ENTRA_CLIENT_ID=<client-id>`
   - `ENTRA_AUDIENCE=api://<client-id>`

### Opção 2: Azure Key Vault (Recomendado para Produção)

Para maior segurança, armazene segredos no Azure Key Vault:

1. Crie um Key Vault no Azure
2. Adicione os segredos:
   - `api-key`
   - `entra-tenant-id`
   - `entra-client-id`
   - `entra-audience`

3. Configure o Container App para acessar o Key Vault:
   - Habilite **Managed Identity** no Container App
   - Conceda permissões ao Key Vault para a Managed Identity
   - Configure variáveis de ambiente referenciando o Key Vault:
     ```
     API_KEY=@Microsoft.KeyVault(SecretUri=https://seu-keyvault.vault.azure.net/secrets/api-key/)
     ```

### Opção 3: Azure Container Apps Authentication (Easy Auth)

O Azure Container Apps também oferece autenticação integrada:

1. No Azure Portal, vá em **Settings** > **Authentication**
2. Clique em **Add identity provider**
3. Selecione **Microsoft** (Entra ID)
4. Configure:
   - **App registration type**: Create new app registration
   - **Name**: Nome da aplicação
   - **Supported account types**: Escolha conforme necessário

**Nota**: Se usar Easy Auth, você pode desabilitar a autenticação customizada (`AUTH_ENABLED=false`) e usar os headers injetados pelo Azure.

## Registro de Aplicação no Entra ID

Para usar autenticação JWT, você precisa registrar uma aplicação no Entra ID:

1. Acesse [Azure Portal](https://portal.azure.com) > **Azure Active Directory** > **App registrations**
2. Clique em **New registration**
3. Configure:
   - **Name**: Nome da sua aplicação
   - **Supported account types**: Escolha conforme necessário
   - **Redirect URI**: (opcional para API)
4. Após criar, anote:
   - **Application (client) ID** → `ENTRA_CLIENT_ID`
   - **Directory (tenant) ID** → `ENTRA_TENANT_ID`
5. Configure **Expose an API**:
   - Defina o **Application ID URI** (ex: `api://seu-client-id`)
   - Adicione escopos se necessário
   - Este será o `ENTRA_AUDIENCE`

## Desenvolvimento Local

Para desenvolvimento local sem autenticação:

```bash
# No .env
AUTH_ENABLED=false
```

**⚠️ ATENÇÃO**: Nunca desabilite autenticação em produção!

## Exemplos de Uso

### Python (requests)

```python
import requests

# Com API Key
headers = {"X-API-Key": "sua-chave-api"}
response = requests.post(
    "https://sua-api.azurecontainerapps.io/workflow/run",
    headers=headers,
    json={"message": "Olá"}
)

# Com JWT Token
from azure.identity import DefaultAzureCredential
from azure.core.credentials import get_bearer_token_provider

credential = DefaultAzureCredential()
token_provider = get_bearer_token_provider(credential, "api://seu-client-id")
token = token_provider()

headers = {"Authorization": f"Bearer {token}"}
response = requests.post(
    "https://sua-api.azurecontainerapps.io/workflow/run",
    headers=headers,
    json={"message": "Olá"}
)
```

### JavaScript/TypeScript

```typescript
// Com API Key
const response = await fetch('https://sua-api.azurecontainerapps.io/workflow/run', {
  method: 'POST',
  headers: {
    'X-API-Key': 'sua-chave-api',
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({ message: 'Olá' }),
});

// Com JWT Token (usando MSAL)
import { PublicClientApplication } from '@azure/msal-browser';

const msalInstance = new PublicClientApplication({
  auth: {
    clientId: 'seu-client-id',
    authority: 'https://login.microsoftonline.com/seu-tenant-id',
  },
});

const accounts = msalInstance.getAllAccounts();
const response = await msalInstance.acquireTokenSilent({
  scopes: ['api://seu-client-id/.default'],
  account: accounts[0],
});

const token = response.accessToken;

const apiResponse = await fetch('https://sua-api.azurecontainerapps.io/workflow/run', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({ message: 'Olá' }),
});
```

## Segurança

### Boas Práticas

1. **Nunca exponha API Keys ou tokens em código cliente**
2. **Use HTTPS sempre** (obrigatório em produção)
3. **Rotacione API Keys periodicamente**
4. **Use Azure Key Vault** para armazenar segredos
5. **Configure CORS adequadamente** no `main.py`
6. **Monitore tentativas de acesso não autorizadas** nos logs

### Rate Limiting

Considere implementar rate limiting para proteger contra abuso:

```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@router.post("/run")
@limiter.limit("10/minute")
async def run_workflow(...):
    ...
```

## Troubleshooting

### Erro 401 Unauthorized

- Verifique se `AUTH_ENABLED=true` está configurado
- Confirme que o header `X-API-Key` ou `Authorization` está sendo enviado
- Valide que a API Key ou token está correto
- Verifique os logs do Container App para mais detalhes

### Token JWT Inválido

- Verifique se `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID` e `ENTRA_AUDIENCE` estão corretos
- Confirme que o token foi obtido para o recurso correto (`ENTRA_AUDIENCE`)
- Verifique se o token não expirou
- Valide que a aplicação está registrada corretamente no Entra ID

### Desenvolvimento Local

Se precisar desabilitar autenticação temporariamente para desenvolvimento:

```bash
AUTH_ENABLED=false
```

**⚠️ Lembre-se**: Reabilite antes de fazer deploy!
