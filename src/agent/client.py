"""
Azure OpenAI client factory for the single-agent runtime.
"""

from openai import AsyncAzureOpenAI
from azure.identity import DefaultAzureCredential, get_bearer_token_provider

from src.core.settings import get_settings


def create_openai_client() -> AsyncAzureOpenAI:
    """
    Creates an AsyncAzureOpenAI client using API key or Azure AD credentials.
    """
    settings = get_settings()

    if settings.azure_openai_api_key:
        return AsyncAzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version or "2024-02-01",
        )

    credential = DefaultAzureCredential()
    token_provider = get_bearer_token_provider(
        credential,
        "https://cognitiveservices.azure.com/.default",
    )
    return AsyncAzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        azure_ad_token_provider=token_provider,
        api_version=settings.azure_openai_api_version or "2024-02-01",
    )
