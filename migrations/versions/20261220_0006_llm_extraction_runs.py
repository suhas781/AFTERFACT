"""LLM extraction runs and widen extraction_method check.

Revision ID: 20261220_0006
Revises: 20261220_0005
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261220_0006"
down_revision: str | None = "20261220_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE extraction_candidates
            DROP CONSTRAINT IF EXISTS extraction_candidates_method_check
        """
    )
    op.execute(
        """
        ALTER TABLE extraction_candidates
            ADD CONSTRAINT extraction_candidates_method_check
            CHECK (extraction_method IN ('rule_based', 'llm_structured_supplier_v1'))
        """
    )

    op.execute(
        """
        CREATE TABLE llm_extraction_runs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            source_version_id UUID NOT NULL
                REFERENCES source_versions (id) ON DELETE RESTRICT,
            source_extraction_id UUID NOT NULL
                REFERENCES source_extractions (id) ON DELETE RESTRICT,
            llm_extraction_id UUID NULL
                REFERENCES source_extractions (id) ON DELETE RESTRICT,
            provider TEXT NOT NULL
                CONSTRAINT llm_extraction_runs_provider_check
                CHECK (char_length(btrim(provider)) > 0),
            model_name TEXT NOT NULL
                CONSTRAINT llm_extraction_runs_model_name_check
                CHECK (char_length(btrim(model_name)) > 0),
            prompt_version TEXT NOT NULL
                CONSTRAINT llm_extraction_runs_prompt_version_check
                CHECK (char_length(btrim(prompt_version)) > 0),
            output_schema_version TEXT NOT NULL
                CONSTRAINT llm_extraction_runs_schema_version_check
                CHECK (char_length(btrim(output_schema_version)) > 0),
            status TEXT NOT NULL
                CONSTRAINT llm_extraction_runs_status_check
                CHECK (status IN (
                    'succeeded',
                    'succeeded_with_invalid_fields',
                    'failed'
                )),
            started_at TIMESTAMPTZ NOT NULL,
            completed_at TIMESTAMPTZ NOT NULL,
            latency_ms DOUBLE PRECISION NOT NULL
                CONSTRAINT llm_extraction_runs_latency_ms_check
                CHECK (latency_ms >= 0),
            input_tokens INTEGER NULL
                CONSTRAINT llm_extraction_runs_input_tokens_check
                CHECK (input_tokens IS NULL OR input_tokens >= 0),
            output_tokens INTEGER NULL
                CONSTRAINT llm_extraction_runs_output_tokens_check
                CHECK (output_tokens IS NULL OR output_tokens >= 0),
            total_tokens INTEGER NULL
                CONSTRAINT llm_extraction_runs_total_tokens_check
                CHECK (total_tokens IS NULL OR total_tokens >= 0),
            estimated_cost_usd NUMERIC(18, 8) NULL
                CONSTRAINT llm_extraction_runs_cost_check
                CHECK (estimated_cost_usd IS NULL OR estimated_cost_usd >= 0),
            error_code TEXT NULL,
            field_results JSONB NOT NULL DEFAULT '{}'::jsonb,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_llm_extraction_runs_source_version_id "
        "ON llm_extraction_runs (source_version_id)"
    )
    op.execute(
        "CREATE INDEX ix_llm_extraction_runs_source_extraction_id "
        "ON llm_extraction_runs (source_extraction_id)"
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_llm_extraction_run_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'llm_extraction_runs are append-only: % is not allowed', TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_llm_extraction_runs_immutable
        BEFORE UPDATE OR DELETE ON llm_extraction_runs
        FOR EACH ROW EXECUTE FUNCTION forbid_llm_extraction_run_mutation()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_llm_extraction_runs_immutable ON llm_extraction_runs")
    op.execute("DROP FUNCTION IF EXISTS forbid_llm_extraction_run_mutation()")
    op.execute("DROP TABLE IF EXISTS llm_extraction_runs")
    op.execute(
        """
        ALTER TABLE extraction_candidates
            DROP CONSTRAINT IF EXISTS extraction_candidates_method_check
        """
    )
    op.execute(
        """
        ALTER TABLE extraction_candidates
            ADD CONSTRAINT extraction_candidates_method_check
            CHECK (extraction_method = 'rule_based')
        """
    )
