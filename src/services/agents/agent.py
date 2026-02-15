"""Fabrica de agentes: le configuracoes em flows/ e cria Agent do Microsoft Agent Framework."""

import os
from pathlib import Path
from typing import Annotated

import yaml
from agent_framework import Agent, tool
from agent_framework.azure import AzureOpenAIResponsesClient
from dotenv import load_dotenv

from tools.rag import rag as _rag_search

PROJECT_ROOT = Path(__file__).parents[2]
FLOWS_DIR = PROJECT_ROOT / "flows"


def _build_client():
    return AzureOpenAIResponsesClient(
        endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.environ["AZURE_OPENAI_API_VERSION"],
        deployment_name=os.environ["AZURE_OPENAI_DEPLOYMENT_NAME"],
    )


def _make_rag_tool(rag_name: str, top_k: int = 5):
    """Cria tool de RAG com rag_name e top_k pre-configurados para o agente."""

    @tool
    def rag(query: Annotated[str, f"Consulta para o indice {rag_name}"]) -> list[dict]:
        f"""Busca documentos no indice '{rag_name}'."""
        return _rag_search(rag_name, query, top_k)

    return rag


def _resolve_tools(agent_name: str, tool_configs: list) -> list:
    """Resolve tools a partir da configuracao do YAML."""
    tools = []
    for cfg in tool_configs:
        if isinstance(cfg, dict) and "rag" in cfg:
            rag_cfg = cfg["rag"]
            tools.append(
                _make_rag_tool(
                    rag_name=rag_cfg["rag_name"],
                    top_k=rag_cfg.get("top_k", 5),
                )
            )
        else:
            raise ValueError(
                f"Agente '{agent_name}' possui tool desconhecida: {cfg}"
            )
    return tools


def _build_participants_block(
    current_agent: str, start_name: str, agents_list: list[dict]
) -> str:
    """Gera bloco de texto com a lista de participantes (exclui o proprio agente e o manager)."""
    lines = [
        f"- `{item['nome']}`: {item['descricao']}"
        for item in agents_list
        if item["nome"] != current_agent and item["nome"] != start_name
    ]
    return "\n".join(lines)


def load_agents(config_path: str | Path | None = None):
    """Carrega agentes e retorna (agents_dict, workflow_config)."""
    load_dotenv(override=False)

    if config_path is None:
        config_path = FLOWS_DIR / "group_chat_workflow.yaml"

    config_path = Path(config_path)
    if not config_path.is_absolute():
        candidate = PROJECT_ROOT / config_path
        if candidate.exists():
            config_path = candidate
        else:
            flow_candidate = FLOWS_DIR / config_path
            if flow_candidate.exists():
                config_path = flow_candidate
            else:
                config_path = candidate

    if not config_path.exists():
        raise FileNotFoundError(
            f"Arquivo de configuracao nao encontrado: {config_path}. "
            f"Use um arquivo existente em '{FLOWS_DIR}'."
        )
    data = yaml.safe_load(config_path.read_text()) or {}
    agents_list = data.get("agents") or []
    if not agents_list:
        raise ValueError("Configuracao invalida: campo 'agents' vazio ou ausente")

    raw_workflow = data.get("workflow") or {}
    workflow_type = (raw_workflow.get("type") or "").strip().lower()
    if not workflow_type:
        workflow_type = "single" if len(agents_list) == 1 else "groupchat"

    start_name = raw_workflow.get("start_agent")
    if not start_name:
        if workflow_type == "single":
            if len(agents_list) != 1:
                raise ValueError(
                    "workflow.start_agent e obrigatorio quando type=single e ha mais de um agente"
                )
            start_name = agents_list[0]["nome"]
        else:
            start_name = agents_list[0]["nome"]

    workflow_config = dict(raw_workflow)
    workflow_config["type"] = workflow_type
    workflow_config["start_agent"] = start_name

    client = _build_client()

    loaded_agents = {}
    for item in agents_list:
        name = item["nome"]
        prompt = (PROJECT_ROOT / item["prompt"]).read_text().strip()
        participants_block = _build_participants_block(name, start_name, agents_list)
        prompt = prompt.replace("{participants}", participants_block)
        tools = _resolve_tools(name, item.get("tools") or [])

        loaded_agents[name] = Agent(
            client=client,
            name=name,
            description=item["descricao"],
            instructions=prompt,
            tools=tools,
        )

    if start_name not in loaded_agents:
        raise ValueError(
            f"Agente inicial '{start_name}' nao encontrado em agents_config.yaml"
        )

    return loaded_agents, workflow_config
