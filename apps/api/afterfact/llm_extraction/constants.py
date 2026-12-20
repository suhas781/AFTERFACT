"""Pinned identifiers for the structured LLM supplier extractor."""

LLM_EXTRACTOR_NAME = "llm_structured_supplier_v1"
LLM_EXTRACTOR_VERSION = "1.0.0"
PROMPT_VERSION = "1.0.0"
OUTPUT_SCHEMA_VERSION = "1.0.0"
PROVIDER_NAME = "openai"

FIELD_NAMES = (
    "supplier_id",
    "bank_reference",
    "effective_at",
    "independent_verification",
)

PREDICATE_MAP = {
    "supplier_id": "supplier_id",
    "bank_reference": "bank_reference",
    "effective_at": "effective_at",
    "independent_verification": "bank_reference_independent_verification",
}
