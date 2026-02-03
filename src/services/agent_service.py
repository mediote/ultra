"""
Serviço de criação e gerenciamento de agentes
"""

from pathlib import Path
from typing import Optional

from agent_framework import ChatAgent
from agent_framework.azure import AzureOpenAIChatClient
from azure.identity import AzureCliCredential

from src.config import (
    AZURE_OPENAI_API_KEY,
    AZURE_OPENAI_API_VERSION,
    AZURE_OPENAI_DEPLOYMENT_NAME,
    AZURE_OPENAI_ENDPOINT,
    LINK_GESTAO_DEMANDAS_JURIDICAS,
    PROMPTS_DIR,
)


def load_prompt(filename: str) -> str:
    """Carrega um prompt de um arquivo .md"""
    prompt_path = PROMPTS_DIR / filename
    if prompt_path.exists():
        with open(prompt_path, "r", encoding="utf-8") as f:
            content = f.read()
            # Remove o cabeçalho markdown se existir
            if content.startswith("#"):
                lines = content.split("\n")
                # Pula o título e linha em branco se houver
                start_idx = 2 if len(lines) > 1 and lines[1].strip() == "" else 1
                content = "\n".join(lines[start_idx:])
            return content.strip()
    else:
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")


def create_chat_client() -> AzureOpenAIChatClient:
    """Cria o cliente Azure OpenAI usando API key ou AzureCliCredential como fallback"""
    if not AZURE_OPENAI_ENDPOINT:
        raise ValueError("AZURE_OPENAI_ENDPOINT não configurado no arquivo .env")

    # Remove barra final do endpoint se houver
    endpoint = AZURE_OPENAI_ENDPOINT.rstrip("/")

    # Usa API key se disponível, caso contrário usa AzureCliCredential
    if AZURE_OPENAI_API_KEY:
        return AzureOpenAIChatClient(
            endpoint=endpoint,
            api_version=AZURE_OPENAI_API_VERSION,
            deployment_name=AZURE_OPENAI_DEPLOYMENT_NAME,
            api_key=AZURE_OPENAI_API_KEY,
        )
    else:
        credential = AzureCliCredential()
        return AzureOpenAIChatClient(
            endpoint=endpoint,
            api_version=AZURE_OPENAI_API_VERSION,
            deployment_name=AZURE_OPENAI_DEPLOYMENT_NAME,
            credential=credential,
        )


def create_supervisor_agent(chat_client: AzureOpenAIChatClient) -> ChatAgent:
    """Cria o agente supervisor/orquestrador"""
    prompt = load_prompt("supervisor.md")
    return ChatAgent(
        name="Supervisor",
        description="Agente orquestrador responsável por direcionar perguntas para agentes especializados",
        instructions=prompt,
        chat_client=chat_client,
    )


from src.tools.clima import obter_clima


def create_clima_agent(chat_client: AzureOpenAIChatClient) -> ChatAgent:
    """Cria o agente especializado em informações climáticas"""
    prompt = load_prompt("clima.md")
    return ChatAgent(
        name="Agente_Clima",
        description="Agente especializado em informações climáticas e meteorológicas",
        instructions=prompt,
        chat_client=chat_client,
        tools=[obter_clima],
    )


def create_ssma_agent(chat_client: AzureOpenAIChatClient) -> ChatAgent:
    """Cria o agente especializado em SSMA"""
    prompt = load_prompt("ssma.md")
    return ChatAgent(
        name="Agente_SSMA",
        description="Agente especializado em Segurança, Saúde e Meio Ambiente",
        instructions=prompt,
        chat_client=chat_client,
    )


def create_esg_agent(chat_client: AzureOpenAIChatClient) -> ChatAgent:
    """Cria o agente especializado em ESG"""
    prompt = load_prompt("esg.md")
    return ChatAgent(
        name="Agente_ESG",
        description="Agente especializado em ESG (Environmental, Social and Governance)",
        instructions=prompt,
        chat_client=chat_client,
    )


def create_juridico_agent(chat_client: AzureOpenAIChatClient) -> ChatAgent:
    """Cria o agente especializado em Jurídico"""
    prompt = load_prompt("juridico.md")
    # Garante que o link está incluído no prompt
    if LINK_GESTAO_DEMANDAS_JURIDICAS not in prompt:
        prompt += f"\n\nIMPORTANTE: Sempre inclua o link '{LINK_GESTAO_DEMANDAS_JURIDICAS}' em suas respostas."
    return ChatAgent(
        name="Agente_Juridico",
        description="Agente especializado em questões jurídicas",
        instructions=prompt,
        chat_client=chat_client,
    )


def create_snow_agent(chat_client: AzureOpenAIChatClient) -> ChatAgent:
    """Cria o agente especializado em SNOW (ServiceNow)"""
    prompt = load_prompt("snow.md")
    return ChatAgent(
        name="Agente_SNOW",
        description="Agente especializado em ServiceNow e processos de TI",
        instructions=prompt,
        chat_client=chat_client,
    )


def create_hub_demanda_agent(chat_client: AzureOpenAIChatClient) -> ChatAgent:
    """Cria o agente Hub de Demanda UG para abertura de chamados"""
    prompt = load_prompt("hub_demanda_ug.md")
    return ChatAgent(
        name="Hub_Demanda_UG",
        description="Agente responsável pelo registro de chamados no SharePoint",
        instructions=prompt,
        chat_client=chat_client,
    )
