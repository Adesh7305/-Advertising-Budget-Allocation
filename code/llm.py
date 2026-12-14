
import json
import os
import sys
import urllib.request
import urllib.error
from threading import Lock


_USAGE = {
    "attempted_calls": 0,
    "successful_calls": 0,
    "failed_calls": 0,
    "fallbacks": 0,
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0,
    "model": None,
}

_USAGE_LOCK = Lock()


def get_usage_stats():
    """Return a snapshot of LLM usage for the current Python process."""
    with _USAGE_LOCK:
        return dict(_USAGE)


def reset_usage_stats():
    """Reset usage counters before a new pipeline run."""
    with _USAGE_LOCK:
        for key in _USAGE:
            _USAGE[key] = None if key == "model" else 0


def enhance_rationale(
    request,
    allocations,
    unallocated,
    decision_metrics,
    comparisons,
    baseline_rationale,
):
    """
    Generate an evidence-grounded rationale.
    Never changes allocations or decision metrics.
    Falls back to the deterministic rationale on failure.
    """
    api_key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")

    if not api_key:
        with _USAGE_LOCK:
            _USAGE["fallbacks"] += 1
        return baseline_rationale

    base_url = os.getenv(
        "LLM_BASE_URL",
        "https://api.openai.com/v1",
    ).rstrip("/")

    model = os.getenv("LLM_MODEL", "gpt-4o-mini")

    context = {
        "request": request,
        "allocations": allocations,
        "unallocated_budget_usd": unallocated,
        "decision_metrics": decision_metrics,
        "comparisons": comparisons,
        "existing_rationale": baseline_rationale,
    }

    prompt = (
        "Write a concise campaign-budget decision rationale using only "
        "the supplied data. Explain the allocation and important "
        "limitations. Do not invent facts, metrics, causes, or evidence. "
        "Do not claim causal effects from descriptive comparisons. "
        "Do not change, question, or recommend changing the supplied "
        "allocations. If evidence is missing, explicitly say so. "
        "Return only the rationale text.\n\n"
        + json.dumps(context, default=str)
    )

    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a careful marketing analytics assistant. "
                    "Use only the supplied evidence."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "temperature": 0.2,
        "max_tokens": 250,
    }

    with _USAGE_LOCK:
        _USAGE["attempted_calls"] += 1
        _USAGE["model"] = model

    try:
        body = json.dumps(payload).encode("utf-8")

        req = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))

        message = result["choices"][0]["message"]
        generated_text = message.get("content")

        if not isinstance(generated_text, str):
            raise ValueError("API returned no text content")

        generated_text = generated_text.strip()

        if not generated_text or len(generated_text) > 2500:
            raise ValueError("Generated rationale was empty or too long")

        usage = result.get("usage", {})

        prompt_tokens = int(usage.get("prompt_tokens", 0) or 0)
        completion_tokens = int(usage.get("completion_tokens", 0) or 0)
        total_tokens = int(
            usage.get(
                "total_tokens",
                prompt_tokens + completion_tokens,
            ) or 0
        )

        with _USAGE_LOCK:
            _USAGE["successful_calls"] += 1
            _USAGE["prompt_tokens"] += prompt_tokens
            _USAGE["completion_tokens"] += completion_tokens
            _USAGE["total_tokens"] += total_tokens

        return generated_text

    except Exception as error:
        with _USAGE_LOCK:
            _USAGE["failed_calls"] += 1
            _USAGE["fallbacks"] += 1

        print(
            f"LLM fallback: {type(error).__name__}: {error}",
            file=sys.stderr,
        )

        return baseline_rationale
