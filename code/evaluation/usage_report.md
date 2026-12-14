# Usage and Cost Report

## Execution Summary

- Execution mode: Hybrid (deterministic Python pipeline with optional LLM-assisted rationale generation)
- External LLM provider: Google Gemini API
- Model: `gemini-3.5-flash-lite`

## LLM Usage

| Metric | Actual usage |
|---|---:|
| Total requests processed | 500 |
| LLM calls attempted | 500 |
| Successful LLM calls | 82 |
| Failed LLM calls | 418 |
| Deterministic fallback rationales | 418 |
| Prompt tokens | 86,955 |
| Completion tokens | 12,678 |
| Total tokens | 99,633 |

## Cost

- Estimated model cost: Not calculated.
- Reason: Exact billing rates and account-specific charges were not independently verified.

## Execution Notes

- All 500 requests were successfully processed.
- LLM-generated content was limited to rationale enhancement.
- Budget allocation, decision metrics, comparisons, creative recommendations, and evidence retrieval were handled by the deterministic pipeline.
- When the Gemini API returned errors, the system used deterministic fallback rationales.
- API errors included HTTP 429 (Too Many Requests) and HTTP 503 (Service Unavailable).
- The final output passed the project's structural evaluator with 500 rows and zero reported issues.

## Reproducibility

The run's usage counters were recorded in `evaluation/llm_usage.json`.

These figures describe the completed 500-request execution, not development-time API usage.
