"""
Configurações e variáveis de ambiente usando Pydantic Settings
"""

from functools import lru_cache
from pathlib import Path

from pydantic import ConfigDict, Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # Azure OpenAI
    azure_openai_api_key: str = Field(..., alias="AZURE_OPENAI_API_KEY")
    azure_openai_api_version: str = Field(
        default="2024-02-15-preview", alias="AZURE_OPENAI_API_VERSION"
    )
    azure_openai_endpoint: str = Field(..., alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_deployment_name: str = Field(
        default="gpt-4o-mini", alias="AZURE_OPENAI_DEPLOYMENT_NAME"
    )

    # Azure AI Search
    azure_search_endpoint: str = Field(..., alias="AZURE_SEARCH_ENDPOINT")
    azure_search_index: str = Field(..., alias="AZURE_SEARCH_INDEX")
    azure_search_api_key: str = Field(..., alias="AZURE_SEARCH_API_KEY")

    # Root path
    base_dir: Path = Path(__file__).resolve().parent.parent

    # Prompt directory
    @property
    def prompts_dir(self) -> Path:
        """Retorna o diretório de prompts"""
        return self.base_dir / "prompts"


@lru_cache()
def get_settings() -> Settings:
    """Retorna a instância de Settings (com cache)"""
    return Settings()
