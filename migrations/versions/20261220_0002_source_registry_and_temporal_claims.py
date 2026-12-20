"""Source registry and bitemporal claim assertions.

Revision ID: 20261220_0002
Revises: 20261220_0001
Create Date: 2026-12-20

Creates source_documents, source_versions, claim_assertions, and
claim_assertion_events with closed-open tstzrange semantics, immutability
triggers, and non-overlapping recorded_during per assertion series.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261220_0002"
down_revision: str | None = "20261220_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.execute(
        """
        CREATE TABLE source_documents (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            source_type TEXT NOT NULL
                CONSTRAINT source_documents_source_type_check
                CHECK (source_type IN ('pdf', 'xlsx', 'email', 'api_record', 'other')),
            display_name TEXT NOT NULL
                CONSTRAINT source_documents_display_name_check
                CHECK (char_length(btrim(display_name)) > 0),
            external_reference TEXT NULL,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
        )
        """
    )

    op.execute(
        """
        CREATE TABLE source_versions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            source_document_id UUID NOT NULL
                REFERENCES source_documents (id) ON DELETE RESTRICT,
            version_number INTEGER NOT NULL
                CONSTRAINT source_versions_version_number_check
                CHECK (version_number > 0),
            content_sha256 TEXT NOT NULL
                CONSTRAINT source_versions_content_sha256_check
                CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
            media_type TEXT NOT NULL
                CONSTRAINT source_versions_media_type_check
                CHECK (char_length(btrim(media_type)) > 0),
            byte_size BIGINT NOT NULL
                CONSTRAINT source_versions_byte_size_check
                CHECK (byte_size >= 0),
            storage_uri TEXT NULL,
            source_issued_at TIMESTAMPTZ NULL,
            received_at TIMESTAMPTZ NOT NULL,
            recorded_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            CONSTRAINT source_versions_document_version_unique
                UNIQUE (source_document_id, version_number)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE claim_assertions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            assertion_series_id UUID NOT NULL,
            version_number INTEGER NOT NULL
                CONSTRAINT claim_assertions_version_number_check
                CHECK (version_number > 0),
            source_version_id UUID NOT NULL
                REFERENCES source_versions (id) ON DELETE RESTRICT,
            subject_key TEXT NOT NULL
                CONSTRAINT claim_assertions_subject_key_check
                CHECK (char_length(btrim(subject_key)) > 0),
            predicate TEXT NOT NULL
                CONSTRAINT claim_assertions_predicate_check
                CHECK (char_length(btrim(predicate)) > 0),
            object_value JSONB NOT NULL,
            valid_during TSTZRANGE NOT NULL,
            recorded_during TSTZRANGE NOT NULL,
            source_locator JSONB NOT NULL DEFAULT '{}'::jsonb,
            assertion_origin TEXT NOT NULL
                CONSTRAINT claim_assertions_assertion_origin_check
                CHECK (assertion_origin IN (
                    'human', 'rule_extract', 'llm_extract', 'system', 'import'
                )),
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT claim_assertions_series_version_unique
                UNIQUE (assertion_series_id, version_number),
            CONSTRAINT claim_assertions_valid_during_shape_check
                CHECK (
                    NOT isempty(valid_during)
                    AND lower_inf(valid_during) = false
                    AND lower_inc(valid_during) = true
                    AND upper_inc(valid_during) = false
                ),
            CONSTRAINT claim_assertions_recorded_during_shape_check
                CHECK (
                    NOT isempty(recorded_during)
                    AND lower_inf(recorded_during) = false
                    AND lower_inc(recorded_during) = true
                    AND upper_inc(recorded_during) = false
                ),
            CONSTRAINT claim_assertions_recorded_during_excl
                EXCLUDE USING gist (
                    assertion_series_id WITH =,
                    recorded_during WITH &&
                )
        )
        """
    )

    op.execute(
        """
        CREATE TABLE claim_assertion_events (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            assertion_id UUID NOT NULL
                REFERENCES claim_assertions (id) ON DELETE RESTRICT,
            related_assertion_id UUID NULL
                REFERENCES claim_assertions (id) ON DELETE RESTRICT,
            event_type TEXT NOT NULL
                CONSTRAINT claim_assertion_events_event_type_check
                CHECK (event_type IN (
                    'asserted', 'verified', 'disputed',
                    'corrected', 'superseded', 'retracted'
                )),
            recorded_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            actor_type TEXT NOT NULL
                CONSTRAINT claim_assertion_events_actor_type_check
                CHECK (actor_type IN (
                    'system', 'human', 'rule', 'llm', 'import'
                )),
            actor_reference TEXT NULL,
            event_payload JSONB NOT NULL DEFAULT '{}'::jsonb
        )
        """
    )

    # Indexes
    op.execute(
        "CREATE INDEX ix_source_versions_source_document_id ON source_versions (source_document_id)"
    )
    op.execute(
        "CREATE INDEX ix_claim_assertions_source_version_id ON claim_assertions (source_version_id)"
    )
    op.execute(
        "CREATE INDEX ix_claim_assertions_assertion_series_id "
        "ON claim_assertions (assertion_series_id)"
    )
    op.execute("CREATE INDEX ix_claim_assertions_subject_key ON claim_assertions (subject_key)")
    op.execute(
        "CREATE INDEX ix_claim_assertions_valid_during "
        "ON claim_assertions USING gist (valid_during)"
    )
    op.execute(
        "CREATE INDEX ix_claim_assertions_recorded_during "
        "ON claim_assertions USING gist (recorded_during)"
    )
    op.execute(
        "CREATE INDEX ix_claim_assertion_events_assertion_id "
        "ON claim_assertion_events (assertion_id)"
    )

    # Immutability: source_versions
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_source_version_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION
                'source_versions are immutable: % is not allowed',
                TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_source_versions_immutable
        BEFORE UPDATE OR DELETE ON source_versions
        FOR EACH ROW
        EXECUTE FUNCTION forbid_source_version_mutation()
        """
    )

    # Immutability: claim_assertion_events
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_claim_assertion_event_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION
                'claim_assertion_events are append-only: % is not allowed',
                TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_claim_assertion_events_immutable
        BEFORE UPDATE OR DELETE ON claim_assertion_events
        FOR EACH ROW
        EXECUTE FUNCTION forbid_claim_assertion_event_mutation()
        """
    )

    # Controlled update: claim_assertions may only close unbounded recorded_during once
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_claim_assertion_recorded_close()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION
                    'claim_assertions cannot be deleted'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
               OR NEW.assertion_series_id IS DISTINCT FROM OLD.assertion_series_id
               OR NEW.version_number IS DISTINCT FROM OLD.version_number
               OR NEW.source_version_id IS DISTINCT FROM OLD.source_version_id
               OR NEW.subject_key IS DISTINCT FROM OLD.subject_key
               OR NEW.predicate IS DISTINCT FROM OLD.predicate
               OR NEW.object_value IS DISTINCT FROM OLD.object_value
               OR NEW.valid_during IS DISTINCT FROM OLD.valid_during
               OR NEW.source_locator IS DISTINCT FROM OLD.source_locator
               OR NEW.assertion_origin IS DISTINCT FROM OLD.assertion_origin
               OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
                RAISE EXCEPTION
                    'claim_assertions content and provenance are immutable'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF NEW.recorded_during IS NOT DISTINCT FROM OLD.recorded_during THEN
                RETURN NEW;
            END IF;

            -- Permit only: close previously unbounded upper bound once.
            IF upper_inf(OLD.recorded_during) = false THEN
                RAISE EXCEPTION
                    'recorded_during can only be closed once'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF lower(NEW.recorded_during) IS DISTINCT FROM lower(OLD.recorded_during)
               OR lower_inc(NEW.recorded_during) IS DISTINCT FROM lower_inc(OLD.recorded_during)
               OR upper_inc(NEW.recorded_during) <> false
               OR upper_inf(NEW.recorded_during) = true
               OR isempty(NEW.recorded_during)
               OR lower_inf(NEW.recorded_during) THEN
                RAISE EXCEPTION
                    'recorded_during update must only set a finite exclusive upper bound'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            IF upper(NEW.recorded_during) <= lower(NEW.recorded_during) THEN
                RAISE EXCEPTION
                    'recorded_during upper bound must be greater than lower bound'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;

            RETURN NEW;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_claim_assertions_recorded_close
        BEFORE UPDATE OR DELETE ON claim_assertions
        FOR EACH ROW
        EXECUTE FUNCTION enforce_claim_assertion_recorded_close()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_claim_assertions_recorded_close ON claim_assertions")
    op.execute("DROP FUNCTION IF EXISTS enforce_claim_assertion_recorded_close()")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_claim_assertion_events_immutable ON claim_assertion_events"
    )
    op.execute("DROP FUNCTION IF EXISTS forbid_claim_assertion_event_mutation()")
    op.execute("DROP TRIGGER IF EXISTS trg_source_versions_immutable ON source_versions")
    op.execute("DROP FUNCTION IF EXISTS forbid_source_version_mutation()")

    op.execute("DROP TABLE IF EXISTS claim_assertion_events")
    op.execute("DROP TABLE IF EXISTS claim_assertions")
    op.execute("DROP TABLE IF EXISTS source_versions")
    op.execute("DROP TABLE IF EXISTS source_documents")
    # Leave btree_gist installed; other objects may depend on it later.
