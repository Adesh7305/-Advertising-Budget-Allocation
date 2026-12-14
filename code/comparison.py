
from collections import defaultdict

from decision_metrics import (
    calculate_delivery_metrics,
    safe_divide,
)


def _latest_record(records):
    """Choose the latest reported record from a group."""
    return max(
        records,
        key=lambda record: record.get("reported_on") or "",
    )


def group_comparisons(evidence, as_of):
    """Group A/B evidence by comparison and arm, respecting the cutoff."""
    grouped = defaultdict(lambda: defaultdict(dict))

    for item in evidence.get("deliveries", []):
        delivery_id = item["delivery"]["delivery_id"]

        for record in item.get("ab_tests", []):
            reported_on = record.get("reported_on")

            if not reported_on or reported_on[:10] > as_of:
                continue

            comparison_id = record.get("comparison_id")
            arm_id = record.get("arm_id")

            if not comparison_id or not arm_id:
                continue

            existing = grouped[comparison_id][arm_id].get(delivery_id)

            if existing is None:
                grouped[comparison_id][arm_id][delivery_id] = {
                    "record": record,
                    "item": item,
                }
            else:
                grouped[comparison_id][arm_id][delivery_id]["record"] = (
                    _latest_record([
                        existing["record"],
                        record,
                    ])
                )

    return grouped


def _assignment_assessment(arm_records):
    """Assess assignment claims without treating keywords as proof."""
    texts = []

    for delivery_entries in arm_records.values():
        for entry in delivery_entries.values():
            record = entry["record"]
            texts.append(
                str(record.get("assignment_method") or "").lower()
            )

    combined = " ".join(texts)

    randomized = any(
        term in combined
        for term in (
            "randomized",
            "random assignment",
            "randomly assigned",
        )
    )

    contamination = any(
        term in combined
        for term in (
            "contaminated",
            "assignment compromised",
            "cross-over",
            "crossover",
            "non-random",
            "nonrandom",
        )
    )

    disjoint_claim = any(
        phrase in combined
        for phrase in (
            "disjoint subjects",
            "distinct eligible keys",
            "one eligible assignment per subject",
            "non-overlapping cohorts",
            "non-overlapping subjects",
            "mutually exclusive",
        )
    )

    if contamination:
        quality = "compromised"
    elif randomized and disjoint_claim:
        quality = "randomized_with_disjoint_cohort_claim"
    elif randomized:
        quality = "randomized_claim_only"
    else:
        quality = "not_established"

    return {
        "quality": quality,
        "randomized_claim": randomized,
        "disjoint_cohort_claim": disjoint_claim,
        "contamination_flag": contamination,
    }


def _analyze_arm(delivery_entries, request, disjoint_claim):
    """Calculate descriptive metrics for one experimental arm."""
    items = [entry["item"] for entry in delivery_entries]

    metrics = [
        calculate_delivery_metrics(
            item,
            request["success_event"],
            request["as_of"],
        )
        for item in items
    ]

    spend = sum(item["spend_usd"] or 0 for item in metrics)
    impressions = sum(item["impressions"] or 0 for item in metrics)
    clicks = sum(item["clicks"] or 0 for item in metrics)

    # Never pool outcomes across deliveries without independently
    # validated cohort-level deduplication evidence.
    outcomes = (
        metrics[0]["primary_outcome_count"]
        if len(metrics) == 1
        else None
    )

    definitions = {
        item["primary_outcome_definition"]
        for item in metrics
        if (
            item["primary_outcome_count"] is not None
            and item["primary_outcome_definition"]
        )
    }

    definition_compatible = (
        len(metrics) == 1
        or (
            len(definitions) == 1
            and all(
                item["primary_outcome_definition"] in definitions
                for item in metrics
                if item["primary_outcome_count"] is not None
            )
        )
    )

    if not definition_compatible:
        outcomes = None

    return {
        "delivery_ids": [
            item["delivery"]["delivery_id"] for item in items
        ],
        "ad_ids": sorted({
            item["ad"]["ad_id"] for item in items
        }),
        "spend_usd": spend,
        "impressions": impressions,
        "clicks": clicks,
        "ctr_pct": (
            clicks / impressions * 100
            if impressions > 0 else None
        ),
        "primary_outcomes": outcomes,
        "cost_per_outcome": safe_divide(spend, outcomes),
        "outcome_definition": (
            next(iter(definitions)) if len(definitions) == 1 else None
        ),
        "outcome_definitions_compatible": definition_compatible,
        "delivery_count": len(items),
    }


def _field_changes(ads):
    """Find catalog fields that actually differ between the arms."""
    if len(ads) < 2:
        return []

    fields = ("ad_copy", "cta", "media_path")
    changed = []

    for field in fields:
        values = {
            ad.get(field) for ad in ads
        }

        if len(values) > 1:
            changed.append(field)

    return changed


def _declared_fields(text):
    """Map declared creative-change descriptions to catalog fields."""
    text = str(text or "").lower()
    fields = set()

    if any(
        word in text
        for word in (
            "copy",
            "caption",
            "headline",
            "opening line",
            "text",
        )
    ):
        fields.add("ad_copy")

    if any(
        word in text
        for word in (
            "cta",
            "call to action",
            "button",
        )
    ):
        fields.add("cta")

    if any(
        word in text
        for word in (
            "video",
            "image",
            "visual",
            "media",
            "creative asset",
        )
    ):
        fields.add("media_path")

    return fields


def _assess_treatment(arm_records):
    """Compare declared treatment changes with actual ad catalog differences."""
    ads_by_id = {}
    changed_descriptions = []
    held_fixed_descriptions = []

    for delivery_entries in arm_records.values():
        for entry in delivery_entries.values():
            ad = entry["item"]["ad"]
            record = entry["record"]

            ads_by_id[ad["ad_id"]] = ad

            changed_descriptions.append(
                record.get("changed_element") or ""
            )

            held_fixed_descriptions.append(
                record.get("held_fixed") or ""
            )

    actual_changes = _field_changes(list(ads_by_id.values()))
    declared_changes = set()

    for description in changed_descriptions:
        declared_changes.update(_declared_fields(description))

    if not actual_changes:
        verification = "unverified"
    elif set(actual_changes).issubset(declared_changes):
        verification = "verified"
    elif declared_changes.intersection(actual_changes):
        verification = "partially_verified"
    else:
        verification = "unverified"

    return {
        "creative_verification": verification,
        "actual_changed_fields": actual_changes,
        "declared_changed_fields": sorted(declared_changes),
        "treatment_isolation": (
            "single_variable"
            if len(actual_changes) == 1
            else "combined_treatment"
            if len(actual_changes) > 1
            else "unknown"
        ),
        "held_fixed_descriptions": sorted(
            set(held_fixed_descriptions)
        ),
    }


def _compare_arms(arms, assignment, treatment):
    """Determine the observed winner and whether stronger conclusions are justified."""
    arm_ids = list(arms)

    if len(arm_ids) != 2:
        return {
            "finding": "Comparison does not contain exactly two arms.",
            "observed_winner": None,
            "causal_conclusion_supported": False,
        }

    first_id, second_id = arm_ids
    first = arms[first_id]
    second = arms[second_id]

    outcome_comparable = (
        first["primary_outcomes"] is not None
        and second["primary_outcomes"] is not None
        and first["outcome_definitions_compatible"]
        and second["outcome_definitions_compatible"]
        and first["outcome_definition"] is not None
        and second["outcome_definition"] is not None
        and first["outcome_definition"] == second["outcome_definition"]
    )

    if outcome_comparable:
        first_value = first["primary_outcomes"]
        second_value = second["primary_outcomes"]
        comparison_metric = "primary_outcomes"
    else:
        first_value = first["ctr_pct"]
        second_value = second["ctr_pct"]
        comparison_metric = "ctr_pct"

    if first_value is None or second_value is None:
        winner = None
        finding = "Insufficient comparable performance data."

    elif first_value == second_value:
        winner = None
        finding = f"Arms are tied on {comparison_metric}."

    elif first_value > second_value:
        winner = first_id
        finding = (
            f"{first_id} has the higher observed {comparison_metric}."
        )

    else:
        winner = second_id
        finding = (
            f"{second_id} has the higher observed {comparison_metric}."
        )

    causal_support = (
        winner is not None
        and outcome_comparable
        and assignment["quality"] == "randomized_with_disjoint_cohort_claim"
        and not assignment["contamination_flag"]
        and treatment["creative_verification"] == "verified"
        and treatment["treatment_isolation"] == "single_variable"
    )

    return {
        "finding": finding,
        "observed_winner": winner,
        "comparison_metric": comparison_metric,
        "outcome_comparable": outcome_comparable,
        "causal_conclusion_supported": causal_support,
    }


def analyze_comparisons(evidence, request):
    """Analyze all A/B comparisons available for one marketing request."""
    grouped = group_comparisons(evidence, request["as_of"])
    results = []

    for comparison_id, arm_records in grouped.items():

        if len(arm_records) != 2:
            results.append({
                "comparison_id": comparison_id,
                "status": "unusable",
                "reason": "Comparison does not contain exactly two arms.",
            })
            continue

        assignment = _assignment_assessment(arm_records)
        treatment = _assess_treatment(arm_records)

        arms = {
            arm_id: _analyze_arm(
                list(deliveries.values()),
                request,
                assignment["disjoint_cohort_claim"],
            )
            for arm_id, deliveries in arm_records.items()
        }

        comparison = _compare_arms(
            arms,
            assignment,
            treatment,
        )

        results.append({
            "comparison_id": comparison_id,
            "status": "analyzed",
            "arms": arms,
            "assignment": assignment,
            "treatment": treatment,
            **comparison,
        })

    return results
