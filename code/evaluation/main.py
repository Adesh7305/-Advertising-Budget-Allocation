import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUESTS = ROOT / "dataset" / "marketing_requests.csv"
OUTPUT = ROOT / "dataset" / "output.csv"
EVAL_DIR = Path(__file__).resolve().parent

EXPECTED = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
]

JSON_COLUMNS = [
    "allocations_json",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
]

def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def main():
    requests = read_csv(REQUESTS)
    outputs = read_csv(OUTPUT)

    errors = []
    request_ids = [r["case_id"] for r in requests]
    output_ids = [r.get("case_id", "") for r in outputs]

    if len(outputs) != len(requests):
        errors.append(f"Row count mismatch: {len(outputs)} outputs vs {len(requests)} requests")

    if len(output_ids) != len(set(output_ids)):
        errors.append("Duplicate case IDs in output")

    if set(request_ids) != set(output_ids):
        errors.append("Output case IDs do not match request case IDs")

    if outputs and list(outputs[0].keys()) != EXPECTED:
        errors.append("Output columns do not exactly match required schema")

    row_errors = {}
    for row in outputs:
        case_id = row.get("case_id", "<missing>")
        issues = []

        for column in JSON_COLUMNS:
            try:
                value = json.loads(row[column])
                if not isinstance(value, list):
                    issues.append(f"{column} must contain a JSON array")
            except Exception as exc:
                issues.append(f"{column} invalid JSON: {exc}")

        try:
            unallocated = float(row["unallocated_budget_usd"])
            if not math.isfinite(unallocated) or unallocated < -0.01:
                issues.append("Invalid or negative unallocated budget")
        except Exception:
            issues.append("Unallocated budget is not numeric")

        if not row.get("rationale", "").strip():
            issues.append("Missing rationale")

        if issues:
            row_errors[case_id] = issues

    if row_errors:
        errors.append(f"{len(row_errors)} rows have validation issues")

    passed = not errors

    verdict_path = EVAL_DIR / "evaluation.md"
    with verdict_path.open("w", encoding="utf-8") as f:
        f.write("# Evaluation Results\n\n")
        f.write("Evaluation type: automated structural validation of the generated predictions.\n\n")
        f.write(f"- Requests: {len(requests)}\n")
        f.write(f"- Output rows: {len(outputs)}\n")
        f.write(f"- Overall structural result: {'PASS' if passed else 'CHECK'}\n")
        f.write(f"- Rows with issues: {len(row_errors)}\n\n")
        f.write("## Validation checks\n\n")
        f.write("- Exact required output columns\n")
        f.write("- Output row count matches scored requests\n")
        f.write("- Unique case IDs and matching request IDs\n")
        f.write("- All JSON output fields parse as arrays\n")
        f.write("- Unallocated budget is numeric and non-negative\n")
        f.write("- Rationale is present\n\n")
        f.write("## Per-case verdicts\n\n")
        f.write("| Case ID | Verdict | Details |\n|---|---|---|\n")
        for case_id in request_ids:
            issues = row_errors.get(case_id, [])
            verdict = "CHECK_SCHEMA" if issues or not passed else "PASS_SCHEMA"
            details = "; ".join(issues) if issues else (
                "Structural checks passed" if passed else "See global validation errors"
            )
            f.write(f"| {case_id} | {verdict} | {details} |\n")
        if errors:
            f.write("\n## Global issues\n\n")
            for error in errors:
                f.write(f"- {error}\n")

    usage_path = EVAL_DIR / "usage_report.md"
    usage_path.write_text(
        "# Usage and Cost Report\n\n"
        "- Execution mode: deterministic Python pipeline\n"
        "- External LLM provider: none\n"
        "- Model: none\n"
        "- Model/API calls: 0\n"
        "- Input tokens: 0\n"
        "- Output tokens: 0\n"
        "- Estimated model cost: USD 0.00\n"
        "- Note: These figures describe model/API usage only; local CPU execution "
        "and development time are not included.\n",
        encoding="utf-8",
    )

    print("Evaluation complete")
    print("Requests:", len(requests))
    print("Output rows:", len(outputs))
    print("Rows with issues:", len(row_errors))
    print("Overall:", "PASS" if passed else "CHECK")
    print("Created:", verdict_path)
    print("Created:", usage_path)

    if errors:
        print("\nIssues:")
        for error in errors:
            print("-", error)

    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
