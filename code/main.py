import csv
import json
import sys
from pathlib import Path
from llm import (
    enhance_rationale,
    get_usage_stats,
    reset_usage_stats,
)

from request import load_requests
from evidence import EvidenceRetriever
from decision_metrics import calculate_delivery_metrics, aggregate_metrics
from constraints import resolve_constraints
from allocation import allocate_budget
from comparison import analyze_comparisons


ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = ROOT / "dataset" / "output.csv"

OUTPUT_FIELDS = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
]


def json_cell(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def money(value):
    return round(float(value or 0), 2)


def normalize_allocations(result):
    """Normalize allocator output into the required submission schema."""
    allocations = []

    for item in result.get("allocations", []):
        if not isinstance(item, dict):
            continue

        ad_id = (
            item.get("ad_id")
            or item.get("ad_variant_id")
        )

        scope_id = item.get("scope_id")

        scope = item.get("scope")
        if isinstance(scope, dict):
            scope_id = scope_id or scope.get("scope_id")

        amount = (
            item.get("allocation_usd")
            or item.get("amount_usd")
            or item.get("allocated_usd")
        )

        if ad_id and scope_id and amount is not None and float(amount) > 0:
            allocations.append({
                "ad_variant_id": ad_id,
                "scope": {"scope_id": scope_id},
                "allocation_usd": money(amount),
            })

    return allocations


def build_decision_metrics(aggregated, request):
    results = []
    metric_name = request.get("secondary_metric")
    operator = request.get("secondary_operator")
    limit = request.get("secondary_limit_pct")

    for (ad_id, scope_id), metrics in aggregated.items():
        objective = request["objective"]
        outcomes = metrics.get("primary_outcomes")
        spend = metrics.get("spend_usd")

        if objective == "cost_per_outcome":
            primary_value = metrics.get("cost_per_outcome")
            primary_unit = "USD"

        elif objective == "max_confirmed_outcomes":
            primary_value = outcomes
            primary_unit = "count"

        elif objective == "net_value":
            outcome_value = request.get("outcome_value_usd")
            incentive_cost = request.get("incentive_cost_usd")

            if (
                outcomes is not None
                and outcome_value is not None
                and incentive_cost is not None
                and spend is not None
                and spend > 0
            ):
                primary_value = (
                    outcomes * (outcome_value - incentive_cost) - spend
                ) / spend
            else:
                primary_value = None

            primary_unit = "return_per_dollar"

        else:
            primary_value = None
            primary_unit = "unknown"

        secondary_values = metrics.get("secondary_metrics", {})
        matching = []

        for key, data in secondary_values.items():
            if key == metric_name or key.startswith(str(metric_name) + "_"):
                if isinstance(data, dict) and data.get("value_pct") is not None:
                    matching.append({
                        "window": key,
                        "value": data["value_pct"],
                    })

        values = [item["value"] for item in matching]
        secondary_value = None

        if values:
            if operator == "<=":
                secondary_value = max(values)
            elif operator == ">=":
                secondary_value = min(values)
            else:
                secondary_value = values[0]

        meets_limit = None

        if secondary_value is not None and limit is not None:
            if operator == "<=":
                meets_limit = secondary_value <= limit
            elif operator == ">=":
                meets_limit = secondary_value >= limit

        results.append({
            "ad_variant_id": ad_id,
            "scope": {"scope_id": scope_id},
            "primary": {
                "name": objective,
                "value": primary_value,
                "unit": primary_unit,
                "status": "confirmed" if primary_value is not None else "pending",
            },
            "secondary": {
                "name": metric_name,
                "value": secondary_value,
                "unit": "percent",
                "status": "confirmed" if secondary_value is not None else "pending",
                "operator": operator,
                "limit": limit,
                "meets_limit": meets_limit,
                "windows": matching,
            },
        })

    return results



def build_creative_recommendations(evidence):
    best_segments = {}

    for item in evidence.get("deliveries", []):
        ad_id = item.get("ad", {}).get("ad_id")

        if not ad_id:
            continue

        for segment in item.get("video_segments", []):
            start = segment.get("segment_start_ms")
            end = segment.get("segment_end_ms")
            playbacks_start = segment.get("playbacks_at_start")
            playbacks_end = segment.get("playbacks_at_end")
            cta_clicks = segment.get("cta_clicks", 0)
            source_id = segment.get("segment_report_id")

            if (
                start is None
                or end is None
                or not playbacks_start
                or playbacks_start <= 0
                or playbacks_end is None
                or not source_id
            ):
                continue

            retention = playbacks_end / playbacks_start
            cta_rate = (
                cta_clicks / playbacks_start
                if playbacks_start > 0 else 0
            )

            candidate = {
                "start": start,
                "end": end,
                "retention": retention,
                "cta_clicks": cta_clicks,
                "cta_rate": cta_rate,
                "source_id": source_id,
            }

            previous = best_segments.get(ad_id)

            if previous is None or (
                retention, cta_rate
            ) > (
                previous["retention"], previous["cta_rate"]
            ):
                best_segments[ad_id] = candidate

    recommendations = []

    for ad_id, segment in best_segments.items():
        start_seconds = segment["start"] / 1000
        end_seconds = segment["end"] / 1000

        def timestamp(seconds):
            minutes = int(seconds // 60)
            remaining = seconds % 60
            return f"{minutes:02d}:{remaining:05.2f}"

        reference = (
            f"{timestamp(start_seconds)}?{timestamp(end_seconds)}"
        )

        retention_pct = segment["retention"] * 100
        cta_clicks = segment["cta_clicks"]

        recommendations.append({
            "ad_variant_id": ad_id,
            "element": "video opening",
            "reference": reference,
            "proposed_change": (
                f"Test the segment at {reference} as the opening. "
                "Keep the original segment content and compare it "
                "against the current opening."
            ),
            "reason": (
                f"This segment retained {retention_pct:.1f}% of its "
                f"starting playbacks and recorded {cta_clicks} CTA clicks. "
                "It is the strongest observed retention segment for this ad; "
                "test whether moving it earlier improves completed outcomes."
            ),
            "source_id": segment["source_id"],
        })

    return recommendations



def build_evidence_refs(evidence):
    refs = []
    seen = set()

    def add(source_id, detail):
        if source_id and source_id not in seen:
            seen.add(source_id)
            refs.append({
                "source_id": str(source_id),
                "detail": detail,
            })

    for scope in evidence.get("scopes", []):
        add(scope.get("scope_id"), "Campaign delivery scope and eligibility")

    for item in evidence.get("deliveries", []):
        delivery = item.get("delivery", {})
        add(delivery.get("delivery_id"), "Historical ad delivery and spend")

        for report in item.get("outcomes", []):
            add(report.get("report_id"), "Reported funnel or qualifying outcome")

        for report in item.get("secondary", []):
            add(report.get("report_id"), "Reported secondary performance metric")

        for report in item.get("ab_tests", []):
            add(report.get("comparison_id"), "Recorded A/B comparison design")

        for segment in item.get("video_segments", []):
            add(segment.get("segment_report_id") or segment.get("report_id") or segment.get("source_id"), "Video segment and creative evidence")

    for limit in evidence.get("limits", []):
        add(limit.get("limit_id"), "Ad-specific spending or capacity constraint")

    return refs


def build_rationale(request, allocations, unallocated, comparisons):
    if allocations:
        funded = len(allocations)
        spent = sum(x["allocation_usd"] for x in allocations)
        summary = (
            f"Allocated ${spent:.2f} across {funded} eligible ad placements "
            f"against the {request['objective']} objective."
        )
    else:
        summary = (
            "No placement received funding because the available evidence "
            "did not establish a sufficiently supported allocation."
        )

    summary += (
        f" ${unallocated:.2f} remains unallocated. "
        "Allocations are subject to recorded eligibility and spending constraints."
    )

    if comparisons:
        summary += (
            f" {len(comparisons)} comparison record(s) were considered; "
            "observed differences are not treated as causal proof without "
            "adequate experimental evidence."
        )

    return summary



def normalize_comparisons(comparison_result):
    """Convert comparison analysis into the required output schema."""

    if isinstance(comparison_result, dict):
        records = comparison_result.get("comparisons", [])
    elif isinstance(comparison_result, list):
        records = comparison_result
    else:
        return []

    normalized = []

    for record in records:
        if not isinstance(record, dict):
            continue

        arms_data = record.get("arms", {})
        treatment = record.get("treatment", {})
        assignment = record.get("assignment", {})

        if not isinstance(arms_data, dict):
            arms_data = {}

        if not isinstance(treatment, dict):
            treatment = {}

        if not isinstance(assignment, dict):
            assignment = {}

        varied = (
            treatment.get("actual_changed_fields")
            or treatment.get("declared_changed_fields")
            or []
        )

        held_fixed = treatment.get("held_fixed_descriptions") or []

        arm_results = {}

        for arm_id, arm in arms_data.items():
            if not isinstance(arm, dict):
                continue

            arm_results[arm_id] = {
                "delivery_ids": arm.get("delivery_ids", []),
                "ad_ids": arm.get("ad_ids", []),
                "spend_usd": arm.get("spend_usd"),
                "primary_outcomes": arm.get("primary_outcomes"),
                "cost_per_outcome": arm.get("cost_per_outcome"),
                "ctr_pct": arm.get("ctr_pct"),
                "outcome_definition": arm.get("outcome_definition"),
            }

        finding = record.get("finding") or "Comparison analyzed."

        winner = record.get("observed_winner")
        metric = record.get("comparison_metric")

        if winner:
            finding += (
                f" Observed winner: {winner} "
                f"based on {metric or 'the reported metric'}."
            )

        causal_supported = record.get(
            "causal_conclusion_supported", False
        )

        if not causal_supported:
            finding += (
                " This is descriptive evidence; "
                "a causal conclusion is not supported."
            )

        if record.get("outcome_comparable") is False:
            finding += (
                " Outcome definitions are not sufficiently "
                "comparable across arms."
            )

        normalized.append({
            "status": "analyzed",
            "comparison_id": record.get("comparison_id"),
            "arms": list(arm_results.keys()),
            "varied": varied,
            "held_fixed": held_fixed,
            "finding": finding,
            "arm_results": arm_results,
            "assignment_quality": assignment.get(
                "quality", record.get("assignment_quality")
            ),
            "treatment_isolation": treatment.get(
                "isolation", record.get("treatment_isolation")
            ),
            "causal_conclusion_supported": causal_supported,
        })

    return normalized


def process_request(request, retriever):
    evidence = retriever.retrieve(
        request["case_id"],
        request["campaign_id"],
        request["as_of"],
    )

    delivery_metrics = [
        calculate_delivery_metrics(
            item,
            request["success_event"],
            request["as_of"],
        )
        for item in evidence["deliveries"]
    ]

    aggregated = aggregate_metrics(delivery_metrics)
    constraints = resolve_constraints(evidence)

    allocation_result = allocate_budget(
        request,
        aggregated,
        constraints,
    )

    allocations = normalize_allocations(allocation_result)

    allocated_total = sum(
        item["allocation_usd"] for item in allocations
    )

    unallocated = max(
        0,
        money(request["budget_usd"] - allocated_total),
    )

    decision_metrics = build_decision_metrics(aggregated, request)

    try:
        comparison_result = analyze_comparisons(evidence, request)
        comparisons = normalize_comparisons(comparison_result)
    except Exception as error:
        print(
            f"Comparison analysis warning for {request['case_id']}: {error}",
            file=sys.stderr,
        )
        comparisons = []

    evidence_refs = build_evidence_refs(evidence)

    creative_recommendations = build_creative_recommendations(evidence)

    baseline_rationale = build_rationale(
        request,
        allocations,
        unallocated,
        comparisons,
    )

    rationale = enhance_rationale(
            request,
            allocations,
            unallocated,
            decision_metrics,
            comparisons,
            baseline_rationale,
    )

    return {
        "case_id": request["case_id"],
        "allocations_json": json_cell(allocations),
        "unallocated_budget_usd": f"{unallocated:.2f}",
        "decision_metrics_json": json_cell(decision_metrics),
        "creative_recommendations_json": json_cell(creative_recommendations),
        "comparisons_json": json_cell(comparisons),
        "evidence_refs_json": json_cell(evidence_refs),
        "rationale": rationale,
    }


def main():
    reset_usage_stats()

    requests = load_requests()  
    retriever = EvidenceRetriever()

    completed = 0
    failures = []

    try:
        with open(
            OUTPUT_PATH,
            "w",
            encoding="utf-8",
            newline="",
        ) as output_file:

            writer = csv.DictWriter(
                output_file,
                fieldnames=OUTPUT_FIELDS,
            )
            writer.writeheader()

            for index, request in enumerate(requests, start=1):
                try:
                    row = process_request(request, retriever)
                    writer.writerow(row)
                    completed += 1

                except Exception as error:
                    failures.append({
                        "case_id": request["case_id"],
                        "error": str(error),
                    })

                    print(
                        f"[{index}/{len(requests)}] FAILED "
                        f"{request['case_id']}: {error}",
                        file=sys.stderr,
                    )

                if index % 25 == 0:
                    print(f"Processed {index}/{len(requests)} requests")

    finally:
        retriever.close()

    print("\nRUN SUMMARY")
    print("=" * 50)
    print("Total requests:", len(requests))
    print("Successfully processed:", completed)
    print("Failed:", len(failures))
    print("Output:", OUTPUT_PATH)

    usage = get_usage_stats()

    usage_path = ROOT / "evaluation" / "llm_usage.json"
    usage_path.parent.mkdir(parents=True, exist_ok=True)

    usage_path.write_text(
        json.dumps(usage, indent=2),
        encoding="utf-8",
    )

    print("\nLLM USAGE")
    print("=" * 50)
    print(json.dumps(usage, indent=2))
    print("Usage report data:", usage_path)

    if failures:
        failure_path = ROOT / "dataset" / "run_failures.json"
        failure_path.write_text(
            json.dumps(failures, indent=2),
            encoding="utf-8",
        )
        print("Failure details:", failure_path)

    if completed != len(requests):
        sys.exit(1)


if __name__ == "__main__":
    main()
