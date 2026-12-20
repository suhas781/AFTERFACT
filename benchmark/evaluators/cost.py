"""Cost estimation from env-configured pricing (never hardcode provider rates)."""

from __future__ import annotations

import os
from typing import Any


def _float_env(name: str) -> float | None:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def estimate_cost_usd(
    *,
    llm_input_tokens: int | None,
    llm_output_tokens: int | None,
    embedding_tokens: int | None = None,
) -> tuple[float | None, str | None]:
    """
    Return (cost_usd, calculation_note).

    Cost is null when any required token count or pricing env var is unavailable.
    """
    in_rate = _float_env("LLM_INPUT_COST_PER_1M_USD")
    out_rate = _float_env("LLM_OUTPUT_COST_PER_1M_USD")
    emb_rate = _float_env("OPENAI_EMBEDDING_COST_PER_1M_USD")

    if llm_input_tokens is None or llm_output_tokens is None:
        return None, "token_usage_unavailable"
    if in_rate is None or out_rate is None:
        return None, "llm_pricing_env_unavailable"

    cost = (llm_input_tokens / 1_000_000.0) * in_rate + (
        llm_output_tokens / 1_000_000.0
    ) * out_rate
    note = "llm_input+output_from_env"

    if embedding_tokens is not None:
        if emb_rate is None:
            return None, "embedding_pricing_env_unavailable"
        cost += (embedding_tokens / 1_000_000.0) * emb_rate
        note = "llm+embedding_from_env"

    return cost, note


def indexing_cost_usd(*, embedding_tokens: int | None) -> tuple[float | None, str | None]:
    if embedding_tokens is None:
        return None, "embedding_tokens_unavailable"
    emb_rate = _float_env("OPENAI_EMBEDDING_COST_PER_1M_USD")
    if emb_rate is None:
        return None, "embedding_pricing_env_unavailable"
    return (embedding_tokens / 1_000_000.0) * emb_rate, "indexing_embedding_from_env"


def cost_config_snapshot() -> dict[str, Any]:
    return {
        "LLM_INPUT_COST_PER_1M_USD": _float_env("LLM_INPUT_COST_PER_1M_USD"),
        "LLM_OUTPUT_COST_PER_1M_USD": _float_env("LLM_OUTPUT_COST_PER_1M_USD"),
        "OPENAI_EMBEDDING_COST_PER_1M_USD": _float_env("OPENAI_EMBEDDING_COST_PER_1M_USD"),
    }
