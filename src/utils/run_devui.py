"""
Script para iniciar o DevUI com registro programático dos agentes.

Este script inicializa a interface de desenvolvimento (DevUI) do Microsoft Agent Framework
para testar e interagir com os agentes especializados e workflows do Hub de Demandas.

Uso:
    python -m src.utils.run_devui
    # ou
    python src/utils/run_devui.py

Acesse: http://localhost:8081
"""

import logging
import sys
from pathlib import Path

# Adiciona o diretório raiz do projeto ao sys.path
# para permitir imports relativos independente de onde o script é executado
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from agent_framework.devui import serve

from src.maf.agents.agent_service import (
    create_chat_client,
    create_esg_agent,
    create_geral_agent,
    create_gmo_agent,
    create_juridico_agent,
    create_snow_agent,
    create_ssma_agent,
    create_supervisor_agent,
)
from src.maf.workflows.group_chat.groupchat_service import groupchat_workflow

# Configura logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Configurações do DevUI
DEVUI_PORT = 8081
DEVUI_HOST = "127.0.0.1"
DEVUI_AUTO_OPEN = True


def main():
    """
    Função principal para inicializar o DevUI.

    Cria todos os agentes e o workflow, registra-os no DevUI e inicia o servidor.
    """
    try:
        logger.info("Iniciando DevUI do Hub de Demandas...")
        logger.info(f"Porta: {DEVUI_PORT}, Host: {DEVUI_HOST}")

        # Cria o cliente Azure OpenAI
        logger.info("Criando cliente Azure OpenAI...")
        chat_client = create_chat_client()
        logger.info("Cliente Azure OpenAI criado com sucesso")

        # Cria todos os agentes
        logger.info("Criando agentes especializados...")
        agent_orquestrador = create_supervisor_agent(chat_client)
        logger.info(f"Agent_Orquestrador criado (tools: {len(getattr(agent_orquestrador, 'tools', []))})")
        
        agent_ultra = create_geral_agent(chat_client)
        logger.info(f"Agent_Ultra criado (tools: {len(getattr(agent_ultra, 'tools', []))})")
        
        agente_ssma = create_ssma_agent(chat_client)
        logger.info(f"Agente_SSMA criado (tools: {len(getattr(agente_ssma, 'tools', []))})")
        if hasattr(agente_ssma, 'tools') and agente_ssma.tools:
            logger.info(f"  Tools do SSMA: {[getattr(t, 'name', str(t)) for t in agente_ssma.tools]}")
        
        agente_esg = create_esg_agent(chat_client)
        logger.info(f"Agente_ESG criado (tools: {len(getattr(agente_esg, 'tools', []))})")
        if hasattr(agente_esg, 'tools') and agente_esg.tools:
            logger.info(f"  Tools do ESG: {[getattr(t, 'name', str(t)) for t in agente_esg.tools]}")
        
        agente_juridico = create_juridico_agent(chat_client)
        logger.info(f"Agente_Juridico criado (tools: {len(getattr(agente_juridico, 'tools', []))})")
        if hasattr(agente_juridico, 'tools') and agente_juridico.tools:
            logger.info(f"  Tools do Jurídico: {[getattr(t, 'name', str(t)) for t in agente_juridico.tools]}")
        
        agente_snow = create_snow_agent(chat_client)
        logger.info(f"Agente_SNOW criado (tools: {len(getattr(agente_snow, 'tools', []))})")
        
        agente_gmo = create_gmo_agent(chat_client)
        logger.info(f"Agente_GMO criado (tools: {len(getattr(agente_gmo, 'tools', []))})")
        if hasattr(agente_gmo, 'tools') and agente_gmo.tools:
            logger.info(f"  Tools do GMO: {[getattr(t, 'name', str(t)) for t in agente_gmo.tools]}")
        
        logger.info("Todos os agentes criados com sucesso")

        # Obtém o workflow singleton
        logger.info("Obtendo workflow GroupChat...")
        ultragaz_workflow = groupchat_workflow._get_or_create_workflow()
        logger.info("Workflow obtido com sucesso")
        
        # Verifica se os agentes do workflow têm tools
        if hasattr(ultragaz_workflow, 'participants'):
            logger.info(f"Workflow tem {len(ultragaz_workflow.participants)} participantes")
            for participant in ultragaz_workflow.participants:
                participant_name = getattr(participant, 'name', 'Unknown')
                tools_count = len(getattr(participant, 'tools', []))
                logger.info(f"  Participante: {participant_name} (tools: {tools_count})")
                if tools_count > 0:
                    tool_names = [getattr(t, 'name', str(t)) for t in getattr(participant, 'tools', [])]
                    logger.info(f"    Tools: {tool_names}")

        # Lista de entidades para registrar no DevUI
        entities = [
            ultragaz_workflow,
            agent_orquestrador,
            agent_ultra,
            agente_ssma,
            agente_esg,
            agente_juridico,
            agente_snow,
            agente_gmo,
        ]

        logger.info(f"Registrando {len(entities)} entidades no DevUI...")
        logger.info(
            "Entidades: Workflow, Agent_Orquestrador, Agent_Ultra, "
            "Agente_SSMA, Agente_ESG, Agente_Juridico, Agente_SNOW, Agente_GMO"
        )
        
        # Nota importante sobre tool calls no DevUI
        logger.info("")
        logger.info("=" * 70)
        logger.info("NOTA: Para ver tool calls no DevUI:")
        logger.info("  - Teste agentes INDIVIDUALMENTE (não pelo workflow)")
        logger.info("  - Tool calls aparecem mais claramente em agentes individuais")
        logger.info("  - No workflow, tool calls podem estar dentro dos eventos")
        logger.info("=" * 70)
        logger.info("")

        # Inicia o servidor DevUI
        logger.info(f"Iniciando servidor DevUI em http://{DEVUI_HOST}:{DEVUI_PORT}")
        logger.info("Pressione Ctrl+C para parar o servidor")

        serve(
            entities=entities,
            port=DEVUI_PORT,
            host=DEVUI_HOST,
            auto_open=DEVUI_AUTO_OPEN,
        )

    except KeyboardInterrupt:
        logger.info("\nServidor DevUI interrompido pelo usuário")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Erro ao iniciar DevUI: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
