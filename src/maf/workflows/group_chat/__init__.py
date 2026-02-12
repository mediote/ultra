"""
Módulo de workflows GroupChat.

Contém a lógica de orquestração e execução (normal e streaming) de workflows.
"""

from src.maf.workflows.group_chat.groupchat_service import (
    groupchat_workflow,
    groupchat_workflow_stream,
)
from src.maf.workflows.group_chat.groupchat_workflow import GroupChatWorkflow
from src.maf.workflows.group_chat.groupchat_workflow_run import GroupChatWorkflowRun
from src.maf.workflows.group_chat.groupchat_workflow_stream import (
    GroupChatWorkflowStream,
)

__all__ = [
    "GroupChatWorkflow",
    "GroupChatWorkflowRun",
    "GroupChatWorkflowStream",
    "groupchat_workflow",
    "groupchat_workflow_stream",
]
