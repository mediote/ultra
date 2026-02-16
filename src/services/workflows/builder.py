"""Monta o workflow a partir dos agentes declarativos e configuracao do YAML."""

from agent_framework.orchestrations import GroupChatBuilder

from services.agents.loader import load_agents


def _build_termination_condition(participant_names: set[str]):
    """Encerra apos a 1a resposta de participante depois da ultima entrada do usuario."""

    def should_terminate(conversation: list) -> bool:
        if not conversation:
            return False

        last_user_idx = -1
        for idx in range(len(conversation) - 1, -1, -1):
            if getattr(conversation[idx], "role", None) == "user":
                last_user_idx = idx
                break

        window_start = last_user_idx + 1 if last_user_idx >= 0 else 0
        return any(
            getattr(msg, "role", None) == "assistant"
            and getattr(msg, "author_name", None) in participant_names
            for msg in conversation[window_start:]
        )

    return should_terminate


def build_workflow(config_path=None):
    """Constroi o workflow GroupChat usando arquivo declarativo em flows/."""
    agents, workflow_config = load_agents(config_path=config_path)
    start_name = workflow_config["start_agent"]

    if start_name not in agents:
        raise ValueError(f"Agente inicial '{start_name}' nao encontrado na configuracao")

    manager_agent = agents[start_name]
    participants = [agent for name, agent in agents.items() if name != start_name]
    participant_names = {agent.name for agent in participants}

    max_rounds = workflow_config.get("max_rounds", 10)

    workflow = (
        GroupChatBuilder(
            participants=participants,
            orchestrator_agent=manager_agent,
            intermediate_outputs=True,
        )
        .with_max_rounds(max_rounds)
        .with_termination_condition(_build_termination_condition(participant_names))
        .build()
    )
    workflow.name = workflow_config.get("name", "Workflow")
    return workflow
