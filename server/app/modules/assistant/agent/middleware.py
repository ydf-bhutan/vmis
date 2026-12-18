"""LangChain agent middleware applied to every model call in a turn."""

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage

from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.services.spending import budgeted


class SpendingMiddleware(AgentMiddleware):
    """Reserve and settle the monthly inference budget around each model call."""

    def __init__(self, config: ProviderConfig):
        self.config = config

    async def awrap_model_call(self, request, handler):
        async with budgeted(self.config) as usage:
            response = await handler(request)
            if len(response.result) == 1:
                message = response.result[0]
                if isinstance(message, AIMessage) and message.usage_metadata:
                    usage.update(
                        input=message.usage_metadata["input_tokens"],
                        output=message.usage_metadata["output_tokens"],
                    )
            return response
