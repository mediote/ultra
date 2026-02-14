"""
Configurações e variáveis de ambiente usando Pydantic Settings
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import AliasChoices, ConfigDict, Field, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # Azure OpenAI
    # API key é opcional quando usando Azure credentials (DefaultAzureCredential)
    azure_openai_api_key: Optional[str] = Field(
        default=None, alias="AZURE_OPENAI_API_KEY"
    )
    azure_openai_api_version: Optional[str] = Field(
        default=None, alias="AZURE_OPENAI_API_VERSION"
    )
    azure_openai_endpoint: str = Field(..., alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_deployment_name: str = Field(
        default="gpt-4o-mini",
        validation_alias=AliasChoices(
            "AZURE_OPENAI_DEPLOYMENT_NAME",
            "AZURE_OPENAI_RESPONSES_DEPLOYMENT_NAME",
        ),
    )

    # Azure AI Search
    azure_search_endpoint: str = Field(..., alias="AZURE_SEARCH_ENDPOINT")
    azure_search_api_key: str = Field(..., alias="AZURE_SEARCH_API_KEY")
    azure_search_top_k: int = Field(default=5, alias="AZURE_SEARCH_TOP_K")

    # Databricks SQL Warehouse
    databricks_server_hostname: Optional[str] = Field(
        default=None, alias="DATABRICKS_SERVER_HOSTNAME"
    )
    databricks_http_path: Optional[str] = Field(
        default=None, alias="DATABRICKS_HTTP_PATH"
    )
    databricks_access_token: Optional[str] = Field(
        default=None, alias="DATABRICKS_ACCESS_TOKEN"
    )

    # Authentication
    auth_enabled: bool = Field(default=False, alias="AUTH_ENABLED")
    api_key: Optional[str] = Field(default=None, alias="API_KEY")

    @field_validator("auth_enabled", mode="before")
    @classmethod
    def parse_auth_enabled(cls, v):
        """Converte string para boolean"""
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.lower().strip() in ("true", "1", "yes", "on", "enabled")
        return bool(v)

    # Entra ID (Microsoft Identity Platform)
    entra_tenant_id: Optional[str] = Field(default=None, alias="ENTRA_TENANT_ID")
    entra_client_id: Optional[str] = Field(default=None, alias="ENTRA_CLIENT_ID")
    entra_audience: Optional[str] = Field(default=None, alias="ENTRA_AUDIENCE")

    # Agent context management
    max_session_turns: int = Field(
        default=20,
        alias="MAX_SESSION_TURNS",
        description="Número máximo de turnos por sessão antes de rotacionar (criar nova sessão)",
    )

    # OpenTelemetry Configuration (opcional)
    enable_otel: Optional[str] = Field(default=None, alias="ENABLE_OTEL")
    enable_instrumentation: Optional[str] = Field(default=None, alias="ENABLE_INSTRUMENTATION")
    enable_console_exporters: Optional[str] = Field(default=None, alias="ENABLE_CONSOLE_EXPORTERS")

    # Root path (volta 1 nível: core -> src)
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
