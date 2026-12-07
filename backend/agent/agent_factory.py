from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

from backend.agent.prompt import SYSTEM_PROMPT
from backend.llm.fallback import HealthAwareFallbackMiddleware
from backend.llm.model import get_models
from backend.tools.parcel_tools import (
    get_current_parcel,
    get_parcel_statistics_tool,
    get_parcel_history_tool,
    get_parcels_by_area,
    get_parcel_overlaps_tool,
    show_parcels_on_map,
)


def create_cadaster_agent():
    """
    Create and return the configured cadastral LangChain agent.

    A new in-memory checkpointer is created for this agent instance.
    Conversations are stored only while the Python process is running.
    """

    models = get_models()

    # Try models in order, skipping any that recently failed
    # (e.g. Gemini 503 "high demand" or 429 quota exhausted).
    middleware = [HealthAwareFallbackMiddleware(models)]

    tools = [
        get_current_parcel,
        get_parcel_statistics_tool,
        get_parcel_history_tool,
        get_parcels_by_area,
        get_parcel_overlaps_tool,
        show_parcels_on_map,
    ]

    checkpointer = InMemorySaver()

    return create_agent(
        model=models[0],
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
        middleware=middleware,
    )