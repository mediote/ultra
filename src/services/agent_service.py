"""
Serviço de criação e gerenciamento de agentes
"""

# pylint: disable=no-name-in-module
from agent_framework.azure import AzureOpenAIResponsesClient

from src.core.settings import get_settings
from src.tools.search_vector_index import create_search_tool

# Obtém as configurações
settings = get_settings()


def load_prompt(filename: str, subfolder: str = None) -> str:
    """
    Carrega um prompt de um arquivo .md

    Args:
        filename: Nome do arquivo (ex: "orquestrador.md")
        subfolder: Subpasta dentro de prompts (ex: "groupchat")
    """
    if subfolder:
        prompt_path = settings.prompts_dir / subfolder / filename
    else:
        prompt_path = settings.prompts_dir / filename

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


def create_responses_client() -> AzureOpenAIResponsesClient:
    """Cria o cliente Azure OpenAI Responses usando API key"""
    if not settings.azure_openai_endpoint:
        raise ValueError("AZURE_OPENAI_ENDPOINT não configurado no arquivo .env")

    if not settings.azure_openai_api_key:
        raise ValueError("AZURE_OPENAI_API_KEY não configurado no arquivo .env")

    # Remove barra final do endpoint se houver
    endpoint: str = str(settings.azure_openai_endpoint).rstrip("/")

    # API version deve ser "preview" para Responses API
    api_version = settings.azure_openai_api_version

    return AzureOpenAIResponsesClient(
        endpoint=endpoint,
        deployment_name=settings.azure_openai_deployment_name,
        api_version=api_version,
        api_key=settings.azure_openai_api_key,
    )


def create_supervisor_agent(responses_client: AzureOpenAIResponsesClient):
    """
    Cria o agente orquestrador

    Args:
        responses_client: Cliente Azure OpenAI Responses
    """
    prompt = load_prompt("orquestrador.md", subfolder="groupchat")

    return responses_client.as_agent(
        name="Agent_Orquestrador",
        instructions=prompt,
    )


def create_ssma_agent(responses_client: AzureOpenAIResponsesClient):
    """Cria o agente especializado em SSMA"""
    prompt = load_prompt("ssma.md", subfolder="groupchat")
    # Índice fixo para SSMA
    index_name = "ragssma"
    search_ssma_tool = create_search_tool(
        index_name=index_name,
        tool_name="ragssma",
        description=(
            "Search SSMA documents using Azure AI Search " "(lexical / hybrid ready)."
        ),
    )
    return responses_client.as_agent(
        name="Agente_SSMA",
        instructions=prompt,
        tools=[search_ssma_tool],
    )


def create_esg_agent(responses_client: AzureOpenAIResponsesClient):
    """Cria o agente especializado em Sustentabilidade"""
    prompt = load_prompt("esg.md", subfolder="groupchat")
    # Índice fixo para ESG
    index_name = "ragsustentabilidade"
    search_esg_tool = create_search_tool(
        index_name=index_name,
        tool_name="ragsustentabilidade",
        description=(
            "Search ESG documents using Azure AI Search " "(lexical / hybrid ready)."
        ),
    )
    return responses_client.as_agent(
        name="Agente_ESG",
        instructions=prompt,
        tools=[search_esg_tool],
    )


def create_juridico_agent(responses_client: AzureOpenAIResponsesClient):
    """Cria o agente especializado em Jurídico"""
    prompt = load_prompt("juridico.md", subfolder="groupchat")
    # Índice fixo para Jurídico
    index_name = "ragjuridico"

    search_juridico_tool = create_search_tool(
        index_name=index_name,
        tool_name="ragjuridico",
        description=(
            "Search Jurídico documents using Azure AI Search "
            "(lexical / hybrid ready)."
        ),
    )
    return responses_client.as_agent(
        name="Agente_Juridico",
        instructions=prompt,
        tools=[search_juridico_tool],
    )


def create_snow_agent(responses_client: AzureOpenAIResponsesClient):
    """Cria o agente especializado em SNOW (ServiceNow)"""
    prompt = load_prompt("snow.md", subfolder="groupchat")
    return responses_client.as_agent(
        name="Agente_SNOW",
        instructions=prompt,
    )


def create_gmo_agent(responses_client: AzureOpenAIResponsesClient):
    """Cria o agente especializado em GMO"""
    prompt = load_prompt("gmo.md", subfolder="groupchat")
    # Índice fixo para GMO
    index_name = "raggmo"
    search_gmo_tool = create_search_tool(
        index_name=index_name,
        tool_name="raggmo",
        description=(
            "Search GMO documents using Azure AI Search " "(lexical / hybrid ready)."
        ),
    )
    return responses_client.as_agent(
        name="Agente_GMO",
        instructions=prompt,
        tools=[search_gmo_tool],
    )


def create_geral_agent(responses_client: AzureOpenAIResponsesClient):
    """Cria o agente Ultra para responder sobre capacidades do sistema"""
    prompt = load_prompt("ultra.md", subfolder="groupchat")
    return responses_client.as_agent(
        name="Agent_Ultra",
        instructions=prompt,
    )
