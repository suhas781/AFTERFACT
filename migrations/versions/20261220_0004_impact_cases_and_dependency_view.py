"""Impact cases and dependency edges view.

Revision ID: 20261220_0004
Revises: 20261220_0003
Create Date: 2026-12-20

Creates a read-only dependency_edges view from existing foreign keys plus
impact_cases / impact_case_events for change-impact analysis.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261220_0004"
down_revision: str | None = "20261220_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE VIEW dependency_edges AS
        SELECT
            'source_to_claim'::text AS edge_type,
            'source_version'::text AS source_node_type,
            ca.source_version_id AS source_node_id,
            'claim_assertion'::text AS target_node_type,
            ca.id AS target_node_id,
            'supports'::text AS dependency_role,
            ca.id AS relationship_id
        FROM claim_assertions ca
        UNION ALL
        SELECT
            'claim_to_decision'::text,
            'claim_assertion'::text,
            de.assertion_id,
            'decision_record'::text,
            de.decision_record_id,
            de.evidence_role,
            de.id
        FROM decision_evidence de
        UNION ALL
        SELECT
            'policy_to_decision'::text,
            'policy_version'::text,
            dr.policy_version_id,
            'decision_record'::text,
            dr.id,
            'governing_policy'::text,
            dr.id
        FROM decision_records dr
        """
    )

    op.execute(
        """
        CREATE TABLE impact_cases (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            decision_record_id UUID NOT NULL
                REFERENCES decision_records (id) ON DELETE RESTRICT,
            trigger_type TEXT NOT NULL
                CONSTRAINT impact_cases_trigger_type_check
                CHECK (trigger_type IN (
                    'assertion_correction',
                    'assertion_supersession',
                    'assertion_retraction',
                    'conflicting_assertion',
                    'policy_version_change'
                )),
            trigger_assertion_id UUID NULL
                REFERENCES claim_assertions (id) ON DELETE RESTRICT,
            trigger_policy_version_id UUID NULL
                REFERENCES policy_versions (id) ON DELETE RESTRICT,
            classification TEXT NOT NULL
                CONSTRAINT impact_cases_classification_check
                CHECK (classification IN (
                    'unaffected',
                    'informational',
                    'review_suggested',
                    'reassessment_required',
                    'blocked_pending_verification'
                )),
            reason_codes JSONB NOT NULL DEFAULT '[]'::jsonb,
            dependency_path JSONB NOT NULL DEFAULT '[]'::jsonb,
            original_decision_hash TEXT NOT NULL
                CONSTRAINT impact_cases_original_decision_hash_check
                CHECK (original_decision_hash ~ '^[0-9a-f]{64}$'),
            dedupe_fingerprint TEXT NOT NULL
                CONSTRAINT impact_cases_dedupe_fingerprint_check
                CHECK (char_length(btrim(dedupe_fingerprint)) > 0),
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT impact_cases_exactly_one_trigger_check
                CHECK (
                    (
                        trigger_assertion_id IS NOT NULL
                        AND trigger_policy_version_id IS NULL
                        AND trigger_type IN (
                            'assertion_correction',
                            'assertion_supersession',
                            'assertion_retraction',
                            'conflicting_assertion'
                        )
                    )
                    OR (
                        trigger_policy_version_id IS NOT NULL
                        AND trigger_assertion_id IS NULL
                        AND trigger_type = 'policy_version_change'
                    )
                ),
            CONSTRAINT impact_cases_dedupe_unique UNIQUE (dedupe_fingerprint)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE impact_case_events (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            impact_case_id UUID NOT NULL
                REFERENCES impact_cases (id) ON DELETE RESTRICT,
            event_type TEXT NOT NULL
                CONSTRAINT impact_case_events_event_type_check
                CHECK (event_type IN (
                    'opened',
                    'review_started',
                    'reassessment_requested',
                    'dismissed',
                    'resolved'
                )),
            actor_type TEXT NOT NULL
                CONSTRAINT impact_case_events_actor_type_check
                CHECK (actor_type IN ('system', 'human')),
            actor_reference TEXT NULL,
            event_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
        )
        """
    )

    op.execute(
        "CREATE INDEX ix_impact_cases_decision_record_id ON impact_cases (decision_record_id)"
    )
    op.execute(
        "CREATE INDEX ix_impact_cases_classification ON impact_cases (classification)"
    )
    op.execute(
        "CREATE INDEX ix_impact_cases_trigger_type ON impact_cases (trigger_type)"
    )
    op.execute(
        "CREATE INDEX ix_impact_cases_trigger_assertion_id ON impact_cases (trigger_assertion_id)"
    )
    op.execute(
        "CREATE INDEX ix_impact_cases_trigger_policy_version_id "
        "ON impact_cases (trigger_policy_version_id)"
    )
    op.execute(
        "CREATE INDEX ix_impact_case_events_impact_case_id "
        "ON impact_case_events (impact_case_id)"
    )
    op.execute(
        "CREATE INDEX ix_impact_case_events_case_created "
        "ON impact_case_events (impact_case_id, created_at)"
    )

    # Impact cases themselves are append-only findings (no UPDATE/DELETE).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_impact_case_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'impact_cases are immutable: % is not allowed', TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_impact_cases_immutable
        BEFORE UPDATE OR DELETE ON impact_cases
        FOR EACH ROW EXECUTE FUNCTION forbid_impact_case_mutation()
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_impact_case_event_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'impact_case_events are append-only: % is not allowed', TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_impact_case_events_immutable
        BEFORE UPDATE OR DELETE ON impact_case_events
        FOR EACH ROW EXECUTE FUNCTION forbid_impact_case_event_mutation()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_impact_case_events_immutable ON impact_case_events")
    op.execute("DROP FUNCTION IF EXISTS forbid_impact_case_event_mutation()")
    op.execute("DROP TRIGGER IF EXISTS trg_impact_cases_immutable ON impact_cases")
    op.execute("DROP FUNCTION IF EXISTS forbid_impact_case_mutation()")
    op.execute("DROP TABLE IF EXISTS impact_case_events")
    op.execute("DROP TABLE IF EXISTS impact_cases")
    op.execute("DROP VIEW IF EXISTS dependency_edges")
