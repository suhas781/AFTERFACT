# AFTERFACT — technical decisions

Append-only log. Never silently rewrite a previous decision. To change course, add a superseding decision that references the original ID.

---

## DEC-0001 — Documentation governance system

| Field | Value |
|---|---|
| Decision ID | DEC-0001 |
| Date | 2026-12-20 |

### Context

The workspace contained only the three v1.1 specification files. Controlled development requires a durable record of project state, technical choices and every meaningful Cursor task before application code begins.

### Decision

Establish `docs/` as the engineering documentation system with:

- `docs/INDEX.md` — central navigation
- `docs/PROJECT_STATE.md` — living progress source of truth
- `docs/DECISIONS.md` — append-only decision log
- `docs/WORKLOG/` — sequential four-digit task records
- `docs/templates/WORKLOG_TEMPLATE.md` — mandatory worklog structure

Mandate that every future meaningful Cursor task creates its own worklog file before implementation changes, and updates INDEX, PROJECT_STATE and (when relevant) DECISIONS as part of definition of done.

### Reasoning

Without sequential worklogs and an explicit project state file, scope creep and unsupported claims are harder to detect. The Blueprint already plans technical docs under `docs/`; governance files sit alongside that plan without replacing Blueprint §20 technical documents.

### Alternatives considered

1. Rely only on Git commits and chat history — rejected: chat is not durable project state; Git is not yet initialised.
2. Put all history in a single changelog — rejected: concurrent/overlapping tasks become hard to audit; sequential per-task files are clearer.
3. Defer documentation until after first code — rejected: user mandate and interview integrity require governance first.

### Consequences

- Every meaningful task incurs documentation overhead before and after code changes.
- Blueprint §20 docs (`architecture.md`, etc.) remain planned for implementation phases; they are not created in this setup task.
- Source specification files at the repository root are preserved and not rewritten.

---

## DEC-0002 — Install always-apply Cursor rules under `.cursor/rules/`

| Field | Value |
|---|---|
| Decision ID | DEC-0002 |
| Date | 2026-12-20 |

### Context

`AFTERFACT_Cursor_Rules_v1.1.mdc` exists at the repository root as the starting engineering-policy document. Cursor always-apply project rules must live under `.cursor/rules/` to take effect persistently. The user also required mandatory sequential task documentation rules.

### Decision

Create `.cursor/rules/afterfact.mdc` with `alwaysApply: true`, incorporating the full v1.1 scope, exclusions, temporal/evaluation/security/engineering standards from the root rules file, plus the mandatory documentation workflow. Preserve the root `AFTERFACT_Cursor_Rules_v1.1.mdc` as the unmodified source policy artifact.

### Reasoning

Root-only rules do not satisfy the installation requirement. Duplicating and extending into `.cursor/rules/` keeps the source file intact while making rules active for all future agent sessions.

### Alternatives considered

1. Move/rename the root `.mdc` into `.cursor/rules/` only — rejected: user required not to delete or silently rewrite source files.
2. Symlink only — rejected: less portable on Windows and unclear for reviewers.
3. Documentation-only reminder without always-apply rules — rejected: insufficient enforcement.

### Consequences

- Agents must follow locked v1.1 scope and documentation procedure on every task.
- If root source rules and installed rules diverge later, a superseding decision must record the change; do not silently edit history.

---

## DEC-0003 — Treat Blueprint v1.1 as sole primary technical specification

| Field | Value |
|---|---|
| Decision ID | DEC-0003 |
| Date | 2026-12-20 |

### Context

Three documents define the project: Blueprint (technical), README (public presentation), Cursor Rules (engineering policy). Implementation must not invent features from attractive adjacent ideas.

### Decision

- Blueprint v1.1 is the primary technical specification for implementation.
- README v1.1 governs public presentation tone, headline placeholders and disclosed limits.
- Cursor Rules (installed) enforce day-to-day engineering policy.
- On conflict between attractiveness and stated acceptance criteria, Blueprint wins; document the conflict before any scope change.

### Reasoning

v1.1 deliberately reduced v1.0 scope for a six-week interview-focused delivery. Multiple “sources of truth” without a hierarchy invite scope expansion.

### Alternatives considered

1. Treat README as co-equal for technical choices — rejected: README is presentation-oriented and intentionally thinner.
2. Allow opportunistic feature adds when easy — rejected: explicit v1.1 exclusions.

### Consequences

- No SDK, OpenTelemetry, outbox, LangGraph, multi-tenancy, extra screens, foundation-model training, or autonomous consequential actions in v1.1.
- Spec issues must be logged (worklog + DECISIONS) with a proposed resolution before changing scope.

---

## DEC-0004 — PostgreSQL 19 pgvector image and host port 15432

| Field | Value |
|---|---|
| Decision ID | DEC-0004 |
| Date | 2026-12-20 |

### Context

R1 foundation requires PostgreSQL 19 with pgvector available for later RAG baselines, without using vectors in the core path. On the development machine, binding host port 5432 failed (access permissions / conflict) and 5433 was already allocated by another Postgres container (`metabase-postgres`).

### Decision

- Pin Compose database image to `pgvector/pgvector:1.0.0-pg19-trixie`.
- Mount named volume `afterfact_pgdata` at `/var/lib/postgresql` (not `/var/lib/postgresql/data`).
- Publish Postgres only on `127.0.0.1:15432` → container `5432`.
- Keep Compose-internal `DATABASE_URL` host as `db:5432`.
- Do not enable or create `vector` tables in this task.

### Reasoning

Matches the mandated image tag and PG19 data-directory layout. Host port remapping preserves inter-container networking while avoiding local port collisions.

### Alternatives considered

1. Use host `5432` — failed on this machine.
2. Use host `5433` — already allocated by Metabase Postgres.
3. Omit host port publish entirely — rejected: host-side tools and docs benefit from a documented loopback port.

### Consequences

- Developers must use `127.0.0.1:15432` when connecting from the host.
- Documentation and `.env.example` comments must mention the remapped port.
- Other machines without the conflict may still use 15432 for consistency unless a superseding decision changes it.

---

## DEC-0005 — uv + CPython 3.12 for local tooling; Alembic via API container on Windows

| Field | Value |
|---|---|
| Decision ID | DEC-0005 |
| Date | 2026-12-20 |

### Context

System Python was 3.11.0; Blueprint prefers 3.12+. `uv` was not installed initially. Host Alembic failed with Application Control blocking `psycopg_binary` DLL loads.

### Decision

- Use `uv` to install CPython 3.12.16, create `.venv`, install the project with `uv pip install -e ".[dev]"`, and maintain `uv.lock`.
- Run Alembic migrations inside the API container (`docker compose exec api alembic …`) as the supported Windows path when host psycopg is blocked.
- Keep FastAPI Docker image on `python:3.12-slim-bookworm`.

### Reasoning

Satisfies requires-python >=3.12 without system Python upgrades. Container-side Alembic uses a Linux binary not subject to the observed Windows Application Control block.

### Alternatives considered

1. Stay on system Python 3.11 — weaker alignment with Blueprint.
2. Force host-only Alembic — blocked by policy on this machine.
3. Switch to asyncpg / pure-Python driver solely to dodge the block — unnecessary complexity for foundation.

### Consequences

- Contributors need `uv` (or an equivalent 3.12 venv) for host tests/lint.
- Windows Application Control environments should prefer container Alembic.
- `opentelemetry-api` appears as a transitive dependency of current FastAPI; AFTERFACT must not add an OpenTelemetry observability stack or instrument the app for that purpose in v1.1.

---

## DEC-0006 — Assertion-series bitemporal model with recorded_during ranges

| Field | Value |
|---|---|
| Decision ID | DEC-0006 |
| Date | 2026-12-20 |

### Context

Blueprint §9 sketched claim assertions with `valid_period` plus `recorded_at` and separate `claim_events`. Task 0003 requires assertion series versioning, closed-open `recorded_during` intervals, and coexistence of conflicting sources.

### Decision

Implement tables `source_documents`, `source_versions`, `claim_assertions`, `claim_assertion_events` in Alembic `20261220_0002` with:

- `valid_during` and `recorded_during` as `tstzrange` `[lower, upper)`.
- `assertion_series_id` + `version_number` uniqueness.
- `btree_gist` exclusion preventing overlapping `recorded_during` within one series only.
- Triggers: immutable `source_versions` and events; assertions allow only a one-time close of unbounded `recorded_during`.
- Field names `subject_key` / `predicate` / `object_value` / `source_locator` as specified for this revision.
- As-of visibility via range containment `@>` on both axes (not `recorded_at <= known_as_of` alone).

Document the mapping in `docs/TEMPORAL_DATA_MODEL.md`.

### Reasoning

Series-scoped recorded intervals make late corrections invisible to earlier knowledge-time queries without mutating content. Cross-source conflicts remain representable because exclusion is series-local.

### Alternatives considered

1. Follow Blueprint column names exactly without series versioning — rejected for this task’s mandatory supersession semantics.
2. Global exclusion on subject+predicate — rejected; would treat source conflicts as errors.
3. Mutable status column as truth — rejected; append-only events required.

### Consequences

- Later Blueprint-oriented code should treat this schema as the implemented R1 evidence model unless superseded.
- Event types and origins are constrained enumerations in CHECK constraints.
- `xlsx` appears as a `source_type` token; Excel ingestion remains out of scope.

---

## DEC-0007 — Compose DATABASE_URL must not inherit host overrides

| Field | Value |
|---|---|
| Decision ID | DEC-0007 |
| Date | 2026-12-20 |

### Context

Host shells sometimes export `DATABASE_URL=…127.0.0.1:15432…` for local tools. Docker Compose interpolated that value into the API container, breaking readiness and Alembic (`connection refused` to 127.0.0.1 inside the container).

### Decision

Set the API service `DATABASE_URL` explicitly to `postgresql+psycopg://…@db:5432/…` using Compose credential variables, without `${DATABASE_URL}` interpolation from the host.

### Reasoning

Container networking must always use Docker DNS hostname `db`.

### Alternatives considered

1. Document “unset DATABASE_URL before compose” only — fragile.
2. Separate `HOST_DATABASE_URL` / `COMPOSE_DATABASE_URL` files — unnecessary for v1.1.

### Consequences

- Host-side tools must set their own `DATABASE_URL`/`AFTERFACT_TEST_DATABASE_URL` when needed.
- `.env` may still list a Compose-oriented URL for documentation; the Compose `environment` block is authoritative for the API container.

---

## DEC-0008 — Immutable decision snapshots with server-side outcomes

| Field | Value |
|---|---|
| Decision ID | DEC-0008 |
| Date | 2026-12-20 |

### Context

Task 0004 requires versioned policies and reconstructible decisions without LLM evaluation or mutable “current status” as truth.

### Decision

- Add `policy_documents` / immutable `policy_versions` and `decision_records` / `decision_snapshots` / `decision_evidence` in Alembic `20261220_0003`.
- Compute outcomes only in `create_decision` via `bank_change_v1` / `require_independent_bank_change_verification`.
- Store a canonical-JSON SHA-256 snapshot sufficient for reconstruction and deterministic replay.
- Block UPDATE/DELETE on policy versions, decision records, snapshots, and evidence links.

### Reasoning

Interview-ready proof packages need pinned evidence and policy hashes. Server-side outcomes prevent clients from forging PASS results.

### Alternatives considered

1. Mutable decision status column — rejected.
2. Client-supplied outcome — rejected.
3. LLM rule evaluation — out of scope / disallowed.

### Consequences

- Replay supports only registered engine versions; others return `unsupported_replay`.
- Later claims/policies cannot rewrite stored snapshots.

---

## DEC-0009 — Dependency edges view and immutable impact cases

| Field | Value |
|---|---|
| Decision ID | DEC-0009 |
| Date | 2026-12-20 |

### Context

Task 0005 requires dependency-aware change impact without inventing a second relationship store or LLM classification.

### Decision

- Expose typed edges via read-only `dependency_edges` VIEW over existing FKs and `decision_evidence`.
- Persist impact findings in append-only `impact_cases` / `impact_case_events` with deterministic classifications and `dedupe_fingerprint`.
- Gate impact by valid-time and recorded/known-time; never rewrite historical decisions or snapshots.

### Reasoning

FK-backed edges remain the single source of truth. Impact cases are review artefacts, not new business decisions.

### Alternatives considered

1. Materialized graph / edge table — rejected (competing truth).
2. LLM classification — disallowed.
3. Auto-invalidate decisions on any related subject change — rejected (false invalidation).

### Consequences

- Only supported paths are evidence and policy links documented in `DEPENDENCY_MODEL.md`.
- `unaffected` results are counted but not persisted.
- Conflict triggers suggest review; they do not auto-invalidate.

---

## DEC-0010 — Local opaque blob store and human-gated rule extraction

| Field | Value |
|---|---|
| Decision ID | DEC-0010 |
| Date | 2026-12-20 |

### Context

Task 0006 requires durable PDF ingestion and a deterministic extraction baseline without cloud storage, OCR, or LLM promotion into the claim ledger.

### Decision

- Store bytes under `SOURCE_STORAGE_ROOT` via `LocalBlobStore` with opaque hex keys; Compose volume `afterfact_source_data` → `/data/sources`.
- Upload assigns the next source version number; duplicate `content_sha256` on the same source is idempotent.
- Persist page-level extractions and rule-based `extraction_candidates`; promote only via explicit human accept using `create_initial_assertion` (new series, no auto-supersede).

### Reasoning

Opaque keys prevent path traversal and filename leakage. Human gating keeps extraction candidates non-authoritative until reviewed.

### Alternatives considered

1. Cloud object storage / provider abstraction — out of scope.
2. Auto-insert LLM/rule output into `claim_assertions` — rejected.
3. OCR for scanned PDFs — out of scope.

### Consequences

- Orphan blobs are possible on crash between rename and commit (documented; no outbox).
- Manual `POST .../versions` remains available without blob storage.

---

## DEC-0011 — One OpenAI structured extraction with server-side spans

| Field | Value |
|---|---|
| Decision ID | DEC-0011 |
| Date | 2026-12-20 |

### Context

Task 0007 requires a single LLM extraction step comparable to the rule-based supplier extractor, with mandatory evidence validation and no agent framework.

### Decision

- Use the official OpenAI Python SDK with `json_object` response format; model via `OPENAI_MODEL` (default `gpt-4o-mini`).
- Persist runs in `llm_extraction_runs`; widen `extraction_method` to include `llm_structured_supplier_v1`.
- Compute character offsets on the server by exact quote match against Task 0006 page text; never trust LLM offsets.
- Create candidates only for span-verified extracted fields; human review remains required.

### Reasoning

Blueprint mandates one hosted provider and forbids tool-using agents. Server-side spans enforce “LLM proposes, code verifies.”

### Alternatives considered

1. Multi-provider router / LangChain / LangGraph — rejected.
2. Trust model-supplied offsets — rejected.
3. Auto-promote LLM candidates to assertions — rejected.

### Consequences

- Live evaluation is optional and reported as NOT_RUN without credentials.
- Re-runs use unique `extractor_version` suffixes to satisfy the source_extractions uniqueness constraint.

### Field naming (not a rename)

Extraction field key `independent_verification` (PDF label / LLM schema / eval fixtures) maps intentionally to claim predicate `bank_reference_independent_verification`, matching Task 0006 `PREDICATE_MAP`. Historical candidates and assertions keep the long predicate; do not rewrite migrations or stored rows.

---

## DEC-0012 — Three-screen React UI + read-only timeline API

| Field | Value |
|---|---|
| Decision ID | DEC-0012 |
| Date | 2026-12-20 |

### Context

Task 0008 requires Evidence Timeline, Decision Inspector and Impact Inbox against real FastAPI contracts. No dedicated timeline list endpoint existed.

### Decision

- Place the UI in `apps/web` (Vite + React + TypeScript + Tailwind).
- Add read-only `GET /api/v1/timeline` aggregating existing tables.
- Enable CORS via `CORS_ORIGINS` for the Vite/nginx origin.
- Compose service `web` serves the static build; local `npm run dev` remains supported.

### Reasoning

Blueprint lists a timeline API; aggregating server-side keeps temporal semantics consistent and avoids N+1 browser fan-out. Exactly three primary screens — no extra consoles.

### Alternatives considered

1. Client-only aggregation from many endpoints — rejected (incomplete list APIs; temporal risk).
2. Extra screens / design-system kits — rejected (scope).

### Consequences

- Timeline is best-effort over current tables; pagination refinements may follow.
- Frontend never mutates decision snapshots; impact actions use existing event POST.

---

## DEC-0013 — ATIB-100 independent GT + dedicated benchmark DB

| Field | Value |
|---|---|
| Decision ID | DEC-0013 |
| Date | 2026-12-20 |

### Context

Task 0010 requires a reproducible comparison of static RAG, timestamp-filtered RAG, and AFTERFACT on 100 synthetic scenarios × 5 candidates without contaminating the development database or circularly labelling GT from production impact code.

### Decision

- Place benchmark code and artefacts under repo-root `benchmark/` with CLI `python -m benchmark.cli`.
- Generate ground truth via `benchmark/ground_truth/reference_rules.py` with AST-enforced isolation from production impact imports.
- Use dedicated database `afterfact_benchmark` (`BENCHMARK_DATABASE_URL`) with Alembic schema for AFTERFACT materialisation and `baseline_rag` schema + pgvector for RAG baselines only.
- Mock runs are non-scoring; only `--mode live --full` may populate public X/Y.

### Reasoning

Independent GT avoids circular evaluation. Isolating pgvector and destructive reload to a benchmark DB protects the primary app database and keeps AFTERFACT’s core path vector-free.

### Alternatives considered

1. Label GT by calling `run_impact_analysis` — rejected (circular).
2. Index RAG into the development DB — rejected (destructive / coupling risk).
3. Parallel reimplementation of AFTERFACT for the benchmark — rejected (must use production impact service).

### Consequences

- Live RAG remains NOT_RUN until API key + pricing env + explicit `--full`.
- Benchmark cleanup may temporarily set `session_replication_role` on the **benchmark** DB only to reload append-only rows.
