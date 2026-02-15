"""CLI simples com GroupChat do Microsoft Agent Framework."""

import asyncio
import argparse
import sys
from pathlib import Path

from agent_framework import AgentResponseUpdate

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from services.agents.agent import load_agents
from services.workflows.group_chat_workflow import build_workflow


def _parse_args():
    parser = argparse.ArgumentParser(description="Executa agentes via workflow ou modo single.")
    parser.add_argument(
        "--config",
        default="group_chat_workflow.yaml",
        help="Arquivo de configuracao em flows/ (ou caminho completo).",
    )
    return parser.parse_args()


def _extract_text_from_event(event):
    """Extrai texto de eventos de workflow e de agente direto."""
    if isinstance(event, AgentResponseUpdate):
        return event.text or ""

    if getattr(event, "type", None) == "output":
        data = getattr(event, "data", None)
        if isinstance(data, AgentResponseUpdate):
            return data.text or ""

    return ""


async def main(config_path: str):
    agents, workflow_config = load_agents(config_path=config_path)
    workflow_type = workflow_config.get("type", "groupchat").lower()
    start_name = workflow_config["start_agent"]

    if start_name not in agents:
        raise ValueError(f"Agente inicial '{start_name}' nao encontrado na configuracao")

    if workflow_type == "single":
        runner = agents[start_name]
        app_name = f"Agente direto ({start_name})"
    elif workflow_type == "groupchat":
        runner = build_workflow(config_path=config_path)
        app_name = "Sistema de agentes (GroupChat)"
    else:
        raise ValueError(f"workflow.type '{workflow_type}' nao suportado")

    print(f"{app_name} iniciado.")
    print("Digite sua pergunta (ou 'sair').\n")

    while True:
        pergunta = input("Voce: ").strip()
        if not pergunta:
            continue
        if pergunta.lower() in {"sair", "exit", "quit"}:
            print("Encerrado.")
            break

        stream = runner.run(pergunta, stream=True)
        print("\nAssistente: ", end="", flush=True)
        async for event in stream:
            text = _extract_text_from_event(event)
            if text:
                print(text, end="", flush=True)
        print("\n")


if __name__ == "__main__":
    args = _parse_args()
    asyncio.run(main(args.config))
