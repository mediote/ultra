# Ultragaz Agents

Sistema de agentes especializados com supervisor orquestrador para a Ultragaz.

## Arquitetura

```
Supervisor (Orquestrador)
    ├── Agente SSMA (Segurança, Saúde e Meio Ambiente)
    ├── Agente ESG (Environmental, Social and Governance)
    ├── Agente Jurídico
    └── Agente SNOW (ServiceNow)
```

## Instalação

1. Instale as dependências:
```bash
pip install -r requirements.txt
```

2. Configure o arquivo `.env`:
```bash
cp .env.example .env
```

Edite o `.env` com suas credenciais:
```env
AZURE_OPENAI_ENDPOINT=https://seu-recurso.openai.azure.com/
AZURE_OPENAI_API_KEY=sua-chave-api-aqui
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o-mini
AZURE_OPENAI_API_VERSION=2024-02-15-preview
```

## Uso

### Testar com DevUI (Recomendado)

```bash
devui . --port 8080
```

Acesse `http://localhost:8080` para testar os agentes na interface web.

### Executar workflow diretamente

```bash
python -c "from ultragaz_workflow import ultragaz_workflow; import asyncio; asyncio.run(ultragaz_workflow.run('Sua pergunta aqui'))"
```

## Estrutura

```
orchestration-agent/
├── prompts/              # Prompts dos agentes (.md)
├── _ultragaz_agents.py   # Código principal dos agentes (interno)
├── ultragaz_workflow.py  # Workflow para DevUI
├── requirements.txt      # Dependências
└── README.md            # Este arquivo
```

## Agentes Disponíveis

- **Supervisor**: Orquestrador que direciona perguntas
- **SSMA**: Segurança, Saúde e Meio Ambiente
- **ESG**: Sustentabilidade e Governança
- **Jurídico**: Questões legais (inclui link Power Apps)
- **SNOW**: ServiceNow e processos de TI
- **Hub de Demanda UG**: Registro de chamados no SharePoint

## Editar Prompts

Os prompts estão em `prompts/*.md`. Edite diretamente para modificar o comportamento dos agentes.
