"""Declare every Vimo tool once and expose only those the account may use.

Filtering here is least privilege for the model: a tool the user cannot use is
never described to it. Each tool still reauthorizes when it runs.
"""

from collections.abc import Callable
from dataclasses import dataclass

from langchain_core.tools import BaseTool

from app.modules.assistant.agent.context import AgentContext
from app.modules.assistant.services.capability_access import Capability


@dataclass(frozen=True)
class ToolSpec:
    name: str
    capability: Capability
    build: Callable[[AgentContext], BaseTool]
    # The tool is offered when the account holds any of these; empty means none needed.
    permissions: tuple[str, ...] = ()
    # Actions attach to a saved turn so the owner can confirm them later.
    requires_turn: bool = False
    # An extra server-computed condition, such as live report scope.
    when: Callable[[AgentContext], bool] | None = None

    def available(self, context: AgentContext) -> bool:
        return (
            context.can(self.capability)
            and (
                not self.permissions
                or any(code in context.permissions for code in self.permissions)
            )
            and (not self.requires_turn or context.turn is not None)
            and (self.when is None or self.when(context))
        )


def all_specs() -> tuple[ToolSpec, ...]:
    # Imported lazily so domain tool modules load only when an agent is built.
    from app.modules.assistant.tools import (
        actions,
        brief,
        coordination,
        inbox,
        knowledge,
        opportunities,
        participation,
        progress,
        reporting,
        resources,
    )

    return (
        *knowledge.SPECS,
        *brief.SPECS,
        *opportunities.SPECS,
        *participation.SPECS,
        *progress.SPECS,
        *inbox.SPECS,
        *resources.SPECS,
        *coordination.SPECS,
        *reporting.SPECS,
        *actions.SPECS,
    )


def build_tools(context: AgentContext) -> list[BaseTool]:
    specs = [spec for spec in all_specs() if spec.available(context)]
    names = [spec.name for spec in specs]
    if len(names) != len(set(names)):
        raise RuntimeError("Vimo tool names must be unique")
    return [spec.build(context) for spec in specs]
