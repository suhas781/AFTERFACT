"""Source extractions, pages, candidates, and review events.

Revision ID: 20261220_0005
Revises: 20261220_0004
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261220_0005"
down_revision: str | None = "20261220_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE source_extractions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            source_version_id UUID NOT NULL
                REFERENCES source_versions (id) ON DELETE RESTRICT,
            extractor_name TEXT NOT NULL
                CONSTRAINT source_extractions_extractor_name_check
                CHECK (char_length(btrim(extractor_name)) > 0),
            extractor_version TEXT NOT NULL
                CONSTRAINT source_extractions_extractor_version_check
                CHECK (char_length(btrim(extractor_version)) > 0),
            status TEXT NOT NULL
                CONSTRAINT source_extractions_status_check
                CHECK (status IN (
                    'succeeded',
                    'succeeded_with_ambiguity',
                    'failed'
                )),
            page_count INTEGER NOT NULL
                CONSTRAINT source_extractions_page_count_check
                CHECK (page_count >= 0),
            total_character_count INTEGER NOT NULL
                CONSTRAINT source_extractions_total_character_count_check
                CHECK (total_character_count >= 0),
            extracted_text_sha256 TEXT NULL
                CONSTRAINT source_extractions_extracted_text_sha256_check
                CHECK (
                    extracted_text_sha256 IS NULL
                    OR extracted_text_sha256 ~ '^[0-9a-f]{64}$'
                ),
            error_code TEXT NULL,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT source_extractions_version_extractor_unique
                UNIQUE (source_version_id, extractor_name, extractor_version)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_source_extractions_source_version_id "
        "ON source_extractions (source_version_id)"
    )

    op.execute(
        """
        CREATE TABLE source_extraction_pages (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            extraction_id UUID NOT NULL
                REFERENCES source_extractions (id) ON DELETE RESTRICT,
            page_number INTEGER NOT NULL
                CONSTRAINT source_extraction_pages_page_number_check
                CHECK (page_number > 0),
            page_text TEXT NOT NULL,
            character_count INTEGER NOT NULL
                CONSTRAINT source_extraction_pages_character_count_check
                CHECK (character_count >= 0),
            page_sha256 TEXT NOT NULL
                CONSTRAINT source_extraction_pages_page_sha256_check
                CHECK (page_sha256 ~ '^[0-9a-f]{64}$'),
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT source_extraction_pages_extraction_page_unique
                UNIQUE (extraction_id, page_number)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_source_extraction_pages_extraction_id "
        "ON source_extraction_pages (extraction_id)"
    )

    op.execute(
        """
        CREATE TABLE extraction_candidates (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            extraction_id UUID NOT NULL
                REFERENCES source_extractions (id) ON DELETE RESTRICT,
            subject_key TEXT NOT NULL
                CONSTRAINT extraction_candidates_subject_key_check
                CHECK (char_length(btrim(subject_key)) > 0),
            predicate TEXT NOT NULL
                CONSTRAINT extraction_candidates_predicate_check
                CHECK (char_length(btrim(predicate)) > 0),
            object_value JSONB NOT NULL,
            valid_during TSTZRANGE NOT NULL,
            source_locator JSONB NOT NULL DEFAULT '{}'::jsonb,
            extraction_method TEXT NOT NULL
                CONSTRAINT extraction_candidates_method_check
                CHECK (extraction_method = 'rule_based'),
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_extraction_candidates_extraction_id "
        "ON extraction_candidates (extraction_id)"
    )

    op.execute(
        """
        CREATE TABLE extraction_candidate_reviews (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            candidate_id UUID NOT NULL
                REFERENCES extraction_candidates (id) ON DELETE RESTRICT,
            decision TEXT NOT NULL
                CONSTRAINT extraction_candidate_reviews_decision_check
                CHECK (decision IN ('accept', 'reject')),
            reviewer_reference TEXT NULL,
            assertion_id UUID NULL
                REFERENCES claim_assertions (id) ON DELETE RESTRICT,
            event_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
            CONSTRAINT extraction_candidate_reviews_one_final UNIQUE (candidate_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_extraction_candidate_reviews_candidate_id "
        "ON extraction_candidate_reviews (candidate_id)"
    )

    # Append-only after successful write for pages, candidates, and reviews.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_extraction_artifact_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% are append-only: % is not allowed', TG_TABLE_NAME, TG_OP
                USING ERRCODE = 'integrity_constraint_violation';
        END;
        $$
        """
    )
    for table in (
        "source_extractions",
        "source_extraction_pages",
        "extraction_candidates",
        "extraction_candidate_reviews",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION forbid_extraction_artifact_mutation()
            """
        )


def downgrade() -> None:
    for table in (
        "extraction_candidate_reviews",
        "extraction_candidates",
        "source_extraction_pages",
        "source_extractions",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
    op.execute("DROP FUNCTION IF EXISTS forbid_extraction_artifact_mutation()")
    op.execute("DROP TABLE IF EXISTS extraction_candidate_reviews")
    op.execute("DROP TABLE IF EXISTS extraction_candidates")
    op.execute("DROP TABLE IF EXISTS source_extraction_pages")
    op.execute("DROP TABLE IF EXISTS source_extractions")
