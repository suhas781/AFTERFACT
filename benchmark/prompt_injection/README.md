# Prompt-injection fixtures (Task 0007)

Exactly 15 hand-written adversarial document texts for AFTERFACT structured LLM extraction.

Each `PI-*.json` file includes: test ID, source text, injection context, expected extraction, security objective, and pass/fail criteria.

Mocked CI tests validate contracts. Live-provider runs use `scripts/run_prompt_injection_eval.py` and must be reported separately.
