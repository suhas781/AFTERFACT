"""Policy versions and immutable decision snapshots.

Revision ID: 20261220_0003
Revises: 20261220_0002
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261220_0003"
down_revision: str | None = "20261220_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE policy_documents (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            policy_key TEXT NOT NULL
                CONSTRAINT policy_documents_policy_key_check
                CHECK (char_length(btrim(policy_key)) > 0),
            title TEXT NOT NULL
                CONSTRAINT policy_documents_title_check
                CHECK (char_length(btrim(title)) > 0),
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT policy_documents_policy_key_unique UNIQUE (policy_key)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE policy_versions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            policy_document_id UUID NOT NULL
                REFERENCES policy_documents (id) ON DELETE RESTRICT,
            version_number INTEGER NOT NULL
                CONSTRAINT policy_versions_version_number_check
                CHECK (version_number > 0),
            content_sha256 TEXT NOT NULL
                CONSTRAINT policy_versions_content_sha256_check
                CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
            policy_content JSONB NOT NULL,
            effective_during TSTZRANGE NOT NULL,
            recorded_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT policy_versions_document_version_unique
                UNIQUE (policy_document_id, version_number),
            CONSTRAINT policy_versions_effective_during_shape_check
                CHECK (
                    NOT isempty(effective_during)
                    AND lower_inf(effective_during) = false
                    AND lower_inc(effective_during) = true
                    AND upper_inc(effective_during) = false
                )
        )
        """
    )

    op.execute(
        """
        CREATE TABLE decision_records (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            decision_key TEXT NOT NULL
                CONSTRAINT decision_records_decision_key_check
                CHECK (char_length(btrim(decision_key)) > 0),
            subject_key TEXT NOT NULL
                CONSTRAINT decision_records_subject_key_check
                CHECK (char_length(btrim(subject_key)) > 0),
            decision_type TEXT NOT NULL
                CONSTRAINT decision_records_decision_type_check
                CHECK (decision_type IN (
                    'supplier_bank_reference_change',
                    'supplier_onboarding'
                )),
            outcome TEXT NOT NULL
                CONSTRAINT decision_records_outcome_check
                CHECK (outcome IN (
                    'PASS',
                    'REVIEW_REQUIRED',
                    'INSUFFICIENT_EVIDENCE'
                )),
            valid_at TIMESTAMPTZ NOT NULL,
            known_at TIMESTAMPTZ NOT NULL,
            policy_version_id UUID NOT NULL
                REFERENCES policy_versions (id) ON DELETE RESTRICT,
            decision_engine_version TEXT NOT NULL
                CONSTRAINT decision_records_engine_version_check
                CHECK (char_length(btrim(decision_engine_version)) > 0),
            decided_at TIMESTAMPTZ NOT NULL,
            recorded_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT decision_records_decision_key_unique UNIQUE (decision_key)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE decision_snapshots (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            decision_record_id UUID NOT NULL
                REFERENCES decision_records (id) ON DELETE RESTRICT,
            snapshot_schema_version TEXT NOT NULL
                CONSTRAINT decision_snapshots_schema_version_check
                CHECK (char_length(btrim(snapshot_schema_version)) > 0),
            snapshot_content JSONB NOT NULL,
            snapshot_sha256 TEXT NOT NULL
                CONSTRAINT decision_snapshots_sha256_check
                CHECK (snapshot_sha256 ~ '^[0-9a-f]{64}$'),
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT decision_snapshots_decision_record_unique
                UNIQUE (decision_record_id)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE decision_evidence (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            decision_record_id UUID NOT NULL
                REFERENCES decision_records (id) ON DELETE RESTRICT,
            assertion_id UUID NOT NULL
                REFERENCES claim_assertions (id) ON DELETE RESTRICT,
            source_version_id UUID NOT NULL
                REFERENCES source_versions (id) ON DELETE RESTRICT,
            evidence_role TEXT NOT NULL
                CONSTRAINT decision_evidence_role_check
                CHECK (evidence_role IN (
                    'previous_bank_reference',
                    'proposed_bank_reference',
                    'independent_verification',
                    'supporting'
                )),
            evidence_order INTEGER NOT NULL
                CONSTRAINT decision_evidence_order_check
                CHECK (evidence_order > 0),
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT decision_evidence_unique_link
                UNIQUE (decision_record_id, assertion_id, evidence_role)
        )
        """
    )

    op.execute(
        "CREATE INDEX ix_policy_versions_policy_document_id ON policy_versions (policy_document_id)"
    )
    op.execute(
        "CREATE INDEX ix_policy_versions_effective_during "
        "ON policy_versions USING gist (effective_during)"
    )
    op.execute("CREATE INDEX ix_decision_records_subject_key ON decision_records (subject_key)")
    op.execute(
        "CREATE INDEX ix_decision_records_policy_version_id ON decision_records (policy_version_id)"
    )
    op.execute(
        "CREATE INDEX ix_decision_evidence_decision_record_id "
        "ON decision_evidence (decision_record_id)"
    )
    op.execute("CREATE INDEX ix_decision_evidence_assertion_id ON decision_evidence (assertion_id)")

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_policy_version_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'policy_versions are immutable: % is not allowed', TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_policy_versions_immutable
        BEFORE UPDATE OR DELETE ON policy_versions
        FOR EACH ROW EXECUTE FUNCTION forbid_policy_version_mutation()
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_decision_record_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'decision_records are immutable: % is not allowed', TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_decision_records_immutable
        BEFORE UPDATE OR DELETE ON decision_records
        FOR EACH ROW EXECUTE FUNCTION forbid_decision_record_mutation()
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_decision_snapshot_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'decision_snapshots are immutable: % is not allowed', TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_decision_snapshots_immutable
        BEFORE UPDATE OR DELETE ON decision_snapshots
        FOR EACH ROW EXECUTE FUNCTION forbid_decision_snapshot_mutation()
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_decision_evidence_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'decision_evidence links are immutable: % is not allowed', TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_decision_evidence_immutable
        BEFORE UPDATE OR DELETE ON decision_evidence
        FOR EACH ROW EXECUTE FUNCTION forbid_decision_evidence_mutation()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_decision_evidence_immutable ON decision_evidence")
    op.execute("DROP FUNCTION IF EXISTS forbid_decision_evidence_mutation()")
    op.execute("DROP TRIGGER IF EXISTS trg_decision_snapshots_immutable ON decision_snapshots")
    op.execute("DROP FUNCTION IF EXISTS forbid_decision_snapshot_mutation()")
    op.execute("DROP TRIGGER IF EXISTS trg_decision_records_immutable ON decision_records")
    op.execute("DROP FUNCTION IF EXISTS forbid_decision_record_mutation()")
    op.execute("DROP TRIGGER IF EXISTS trg_policy_versions_immutable ON policy_versions")
    op.execute("DROP FUNCTION IF EXISTS forbid_policy_version_mutation()")

    op.execute("DROP TABLE IF EXISTS decision_evidence")
    op.execute("DROP TABLE IF EXISTS decision_snapshots")
    op.execute("DROP TABLE IF EXISTS decision_records")
    op.execute("DROP TABLE IF EXISTS policy_versions")
    op.execute("DROP TABLE IF EXISTS policy_documents")
