"""
Microsoft Agent Framework client factory for the single-agent runtime.
"""

from agent_framework.azure import AzureOpenAIResponsesClient
from azure.identity import DefaultAzureCredential

from src.core.settings import get_settings


def create_maf_client() -> AzureOpenAIResponsesClient:
    """
    Creates an AzureOpenAIResponsesClient using API key or Azure credentials.
    """
    settings = get_settings()

    if settings.azure_openai_api_key:
        return AzureOpenAIResponsesClient(
            endpoint=settings.azure_openai_endpoint,
            deployment_name=settings.azure_openai_deployment_name,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version or "2024-10-21",
        )

    return AzureOpenAIResponsesClient(
        endpoint=settings.azure_openai_endpoint,
        deployment_name=settings.azure_openai_deployment_name,
        credential=DefaultAzureCredential(),
        api_version=settings.azure_openai_api_version or "2024-10-21",
    )
