"""Model failover that remembers which models are currently failing.

On the Gemini free tier, models are often overloaded (503) or out of daily
quota (429). Trying them on every request wastes seconds per call, so a
model that fails is put on a cooldown and skipped until it expires.
"""

import logging
import threading
import time
from collections.abc import Callable

from langchain.agents.middleware import AgentMiddleware
from langchain_core.language_models import BaseChatModel

logger = logging.getLogger(__name__)

# How long to skip a model after each kind of failure, in seconds.
QUOTA_COOLDOWN = 30 * 60      # 429: daily/minute quota exhausted
OVERLOAD_COOLDOWN = 60        # 503 / timeout: temporary overload
OTHER_COOLDOWN = 30           # anything else


class ModelsUnavailableError(RuntimeError):
    """Raised when every configured model failed for this request."""


def _cooldown_for(error: Exception) -> float:
    text = f"{type(error).__name__} {error}".upper()

    if "429" in text or "RESOURCE_EXHAUSTED" in text:
        return QUOTA_COOLDOWN

    if any(
        marker in text
        for marker in ("503", "UNAVAILABLE", "TIMEOUT", "TIMED OUT", "DEADLINE")
    ):
        return OVERLOAD_COOLDOWN

    return OTHER_COOLDOWN


def _model_name(model: BaseChatModel) -> str:
    return getattr(model, "model", None) or repr(model)


class HealthAwareFallbackMiddleware(AgentMiddleware):
    """Try models in order, skipping any that failed recently."""

    def __init__(self, models: list[BaseChatModel]) -> None:
        super().__init__()

        if not models:
            raise ValueError("At least one model is required.")

        self.models = models
        self._unavailable_until: dict[str, float] = {}
        self._lock = threading.Lock()

    def _ordered_candidates(self) -> list[BaseChatModel]:
        """Healthy models first (in configured order), then cooling ones."""

        now = time.monotonic()

        with self._lock:
            healthy = [
                model
                for model in self.models
                if self._unavailable_until.get(_model_name(model), 0) <= now
            ]
            cooling = sorted(
                (model for model in self.models if model not in healthy),
                key=lambda model: self._unavailable_until[_model_name(model)],
            )

        # If everything is cooling down, still try them (soonest first)
        # rather than failing without making a single call.
        return healthy or cooling

    def _mark_failed(self, model: BaseChatModel, error: Exception) -> None:
        cooldown = _cooldown_for(error)
        name = _model_name(model)

        with self._lock:
            self._unavailable_until[name] = time.monotonic() + cooldown

        logger.warning(
            "Model %s failed (%s); skipping it for %ss",
            name,
            str(error).splitlines()[0][:120],
            int(cooldown),
        )

    def _mark_ok(self, model: BaseChatModel) -> None:
        with self._lock:
            self._unavailable_until.pop(_model_name(model), None)

    def wrap_model_call(self, request, handler: Callable):
        last_error: Exception | None = None

        for model in self._ordered_candidates():
            try:
                response = handler(request.override(model=model))
            except Exception as error:  # noqa: BLE001 - fail over on anything
                last_error = error
                self._mark_failed(model, error)
                continue

            self._mark_ok(model)
            return response

        raise ModelsUnavailableError(
            "All language models are currently unavailable."
        ) from last_error

    async def awrap_model_call(self, request, handler: Callable):
        last_error: Exception | None = None

        for model in self._ordered_candidates():
            try:
                response = await handler(request.override(model=model))
            except Exception as error:  # noqa: BLE001
                last_error = error
                self._mark_failed(model, error)
                continue

            self._mark_ok(model)
            return response

        raise ModelsUnavailableError(
            "All language models are currently unavailable."
        ) from last_error
