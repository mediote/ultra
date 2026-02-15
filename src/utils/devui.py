"""Inicia o DevUI com todos os agentes definidos em agents_config.yaml."""

import argparse
import sys
from pathlib import Path

from agent_framework.devui import serve

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from services.agents.agent import load_agents
from services.workflows.group_chat_workflow import build_workflow


def _parse_args():
    parser = argparse.ArgumentParser(description="Inicia o DevUI para workflow ou agente unico.")
    parser.add_argument(
        "--config",
        default="group_chat_workflow.yaml",
        help="Arquivo de configuracao em flows/ (ou caminho completo).",
    )
    parser.add_argument(
        "--instrumentation",
        action="store_true",
        help="Habilita telemetria/OTel no DevUI para inspecao de traces.",
    )
    return parser.parse_args()


def main(config_path: str, instrumentation_enabled: bool = False):
    agents, workflow_config = load_agents(config_path=config_path)
    workflow_type = workflow_config.get("type", "groupchat").lower()
    start_name = workflow_config["start_agent"]

    if start_name not in agents:
        raise ValueError(f"Agente inicial '{start_name}' nao encontrado na configuracao")

    if workflow_type == "single":
        entities = [agents[start_name]]
        loaded_name = f"Agente unico carregado: {start_name}."
    elif workflow_type == "groupchat":
        workflow = build_workflow(config_path=config_path)
        entities = [workflow]
        loaded_name = "Workflow GroupChat carregado."
    else:
        raise ValueError(f"workflow.type '{workflow_type}' nao suportado")

    print(loaded_name)
    print("Iniciando DevUI em http://127.0.0.1:8080 ...\n")

    serve(
        entities=entities,
        port=8080,
        host="127.0.0.1",
        auto_open=True,
        instrumentation_enabled=instrumentation_enabled,
    )


if __name__ == "__main__":
    args = _parse_args()
    main(args.config, instrumentation_enabled=args.instrumentation)
