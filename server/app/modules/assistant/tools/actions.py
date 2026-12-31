"""Expose each allowlisted action as a tool that only proposes a change.

Calling one of these tools shows the user a confirmation card. Nothing changes
until the owner selects the card's confirm button.
"""

from langgraph.config import get_stream_writer

from app.modules.assistant.actions import service
from app.modules.assistant.actions.base import ActionHandler
from app.modules.assistant.actions.registry import HANDLERS
from app.modules.assistant.agent.context import AgentContext
from app.modules.assistant.agent.events import ACTION_EVENT
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools.common import vimo_tool
from app.modules.assistant.tools.registry import ToolSpec


def _builder(handler: ActionHandler):
    def build(context: AgentContext):
        async def run(**arguments):
            proposal = await service.propose(
                context, handler, handler.arguments.model_validate(arguments)
            )
            get_stream_writer()(
                {"type": ACTION_EVENT, "action": proposal.model_dump(mode="json")}
            )
            return (
                f"A confirmation card titled '{proposal.title}' is now shown to the "
                "user. Nothing has changed yet: it happens only if they select "
                f"'{proposal.confirm_label}'. Tell them briefly what will happen and "
                "do not say it is done."
            )

        return vimo_tool(
            context,
            name=handler.tool_name,
            description=handler.description,
            args_schema=handler.arguments,
            run=run,
        )

    return build


def _allowed(handler: ActionHandler):
    return lambda context: (
        handler.allowed(context.permissions)
        and (handler.capability is None or context.can(handler.capability))
    )


SPECS = tuple(
    ToolSpec(
        handler.tool_name,
        Capability.ACTIONS,
        _builder(handler),
        requires_turn=True,
        when=_allowed(handler),
    )
    for handler in HANDLERS.values()
)
