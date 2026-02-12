"""
Serviço singleton para workflows GroupChat.

Este módulo exporta instâncias singleton dos workflows para uso nas rotas.
"""

from src.maf.workflows.group_chat.groupchat_workflow_run import (
    GroupChatWorkflowRun,
)
from src.maf.workflows.group_chat.groupchat_workflow_stream import (
    GroupChatWorkflowStream,
)

# Instâncias singleton
groupchat_workflow = GroupChatWorkflowRun()
groupchat_workflow_stream = GroupChatWorkflowStream()

__all__ = ["groupchat_workflow", "groupchat_workflow_stream"]
