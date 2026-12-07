from langchain.agents import create_agent
from langchain.agents.middleware import ModelFallbackMiddleware
from langgraph.checkpoint.memory import InMemorySaver

from backend.agent.prompt import SYSTEM_PROMPT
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

    primary_model, *fallback_models = get_models()

    # If the primary model fails (e.g. Gemini 503 "high demand"),
    # retry the same call on each fallback model in order.
    middleware = (
        [ModelFallbackMiddleware(*fallback_models)] if fallback_models else []
    )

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
        model=primary_model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
        middleware=middleware,
    )