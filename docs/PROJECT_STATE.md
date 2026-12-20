# AFTERFACT — project state

**Last updated:** 2026-12-20 22:50 IST (Asia/Kolkata)

## Identity

| Field | Value |
|---|---|
| Project name | AFTERFACT |
| Version | 1.1 |
| Primary specification | `AFTERFACT_Blueprint_v1.1.md` |
| Build window | 21 December 2026 – 31 January 2027 |

## Current phase

| Field | Value |
|---|---|
| Phase | R3 — ATIB-100 implemented; live scored run NOT_RUN |
| Current release gate | R3 |
| Overall completion | ATIB-100 generator/GT/baselines/CLI shipped; public X/Y remain placeholders |

## Progress

### Completed tasks

- 0001–0009 as previously recorded
- **0010** — ATIB-100 temporal integrity benchmark (`f2ecaf3`)

### Current task

- None — worklog 0010 complete after commit.

### Next task (recommended)

- Explicit live ATIB `--mode live --full` when `OPENAI_API_KEY` + pricing env are set, **or** Week 6 release polish — do not auto-start.

## Known blockers

- Host `psycopg` / PyMuPDF may be incomplete outside Compose; use container pytest for API.
- Live OpenAI extraction / live ATIB RAG **NOT_RUN** until key + explicit commands.
- No public HTTP claim-assertion create API (seed uses internal helpers).

## Latest validation results

| Check | Result |
|---|---|
| Backend pytest (Compose) | **85 passed** |
| Benchmark pytest | **17 passed** |
| ATIB generate/validate | 100 scenarios / 500 assessments |
| ATIB mock `--limit 3` | Non-scoring; AFTERFACT exact-match 1.0 on sample |
| ATIB live `--full` | **NOT_RUN** |

## Latest Git commit

- `f2ecaf3` — feat: add ATIB-100 temporal integrity benchmark (Task 0010)
