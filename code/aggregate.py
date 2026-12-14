
from collections import defaultdict


def aggregate_by_ad_and_scope(delivery_metrics):
    groups = defaultdict(lambda: {
        "spend_usd": 0,
        "impressions": 0,
        "clicks": 0,
        "delivery_count": 0,
        "deliveries_with_outcomes": 0,
        "known_primary_outcomes": [],
    })

    for item in delivery_metrics:
        key = (item["ad_id"], item["scope_id"])
        group = groups[key]

        group["spend_usd"] += item["spend_usd"]
        group["impressions"] += item["impressions"]
        group["clicks"] += item["clicks"]
        group["delivery_count"] += 1

        outcome_count = item.get("primary_outcome_count")

        if outcome_count is not None:
            group["known_primary_outcomes"].append(outcome_count)
            group["deliveries_with_outcomes"] += 1

    results = {}

    for (ad_id, scope_id), group in groups.items():
        impressions = group["impressions"]
        clicks = group["clicks"]
        delivery_count = group["delivery_count"]

        if delivery_count == 1:
            outcomes = (
                group["known_primary_outcomes"][0]
                if len(group["known_primary_outcomes"]) == 1
                else None
            )
            aggregation_status = "single_delivery"
        else:
            outcomes = None
            aggregation_status = "unknown_cohort_overlap"

        results[(ad_id, scope_id)] = {
            "ad_id": ad_id,
            "scope_id": scope_id,
            "spend_usd": group["spend_usd"],
            "impressions": impressions,
            "clicks": clicks,
            "delivery_count": delivery_count,
            "deliveries_with_outcomes": group["deliveries_with_outcomes"],
            "missing_primary_deliveries": (
                delivery_count - group["deliveries_with_outcomes"]
            ),
            "primary_outcomes": outcomes,
            "primary_outcome_aggregation_status": aggregation_status,
            "ctr_pct": (
                clicks / impressions * 100
                if impressions > 0 else None
            ),
            "cost_per_outcome": (
                group["spend_usd"] / outcomes
                if outcomes is not None and outcomes > 0
                else None
            ),
        }

    return results
