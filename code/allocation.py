
import math
from collections import defaultdict


def meets_secondary_limit(metrics, request):
    metric_name = request.get("secondary_metric")
    operator = request.get("secondary_operator")
    limit = request.get("secondary_limit_pct")

    if not metric_name or operator is None or limit is None:
        return True

    matching = [
        value
        for key, value in metrics.get("secondary_metrics", {}).items()
        if key == metric_name or key.startswith(metric_name + "_")
    ]

    if not matching:
        return False

    values = [
        item["value_pct"]
        for item in matching
        if item.get("value_pct") is not None
    ]

    if not values:
        return False

    if operator == "<=":
        return all(value <= limit for value in values)
    if operator == ">=":
        return all(value >= limit for value in values)
    if operator == "<":
        return all(value < limit for value in values)
    if operator == ">":
        return all(value > limit for value in values)
    if operator == "==":
        return all(value == limit for value in values)

    return False




def objective_score(metrics, objective, request):
    """Return a score where higher is better."""

    if objective == "cost_per_outcome":
        value = metrics.get("cost_per_outcome")
        if value is None or value <= 0:
            return None
        return 1 / value

    if objective in ("ctr", "ctr_pct"):
        value = metrics.get("ctr_pct")
        if value is None or value <= 0:
            return None
        return value

    if objective == "max_confirmed_outcomes":
        outcomes = metrics.get("primary_outcomes")
        if outcomes is None or outcomes < 0:
            return None
        return float(outcomes)

    if objective == "net_value":
        outcomes = metrics.get("primary_outcomes")
        spend = metrics.get("spend_usd")
        outcome_value = request.get("outcome_value_usd")
        incentive_cost = request.get("incentive_cost_usd")

        if incentive_cost is None or not math.isfinite(float(incentive_cost)):
            incentive_cost = 0

        if (
            outcomes is None
            or spend is None
            or spend <= 0
            or outcome_value is None
            or not math.isfinite(float(outcome_value))
        ):
            return None

        net_value = (
            outcomes * (float(outcome_value) - float(incentive_cost))
            - spend
        )

        return net_value / spend

    if objective in ("clicks", "impressions", "primary_outcomes"):
        value = metrics.get(objective)
        if value is None or value <= 0:
            return None
        return value

    return None



def allocate_budget(request, aggregated_metrics, constraints):
    budget = float(request["budget_usd"])

    if budget <= 0:
        return {
            "allocations": [],
            "unallocated_budget_usd": max(0, budget),
            "rejected_candidates": [],
            "status": "no_budget"
        }

    candidates = []
    rejected = []

    for key, metrics in aggregated_metrics.items():
        ad_id, scope_id = key
        constraint = constraints.get(key)

        def reject(reason):
            rejected.append({
                "ad_id": ad_id,
                "scope_id": scope_id,
                "reason": reason
            })

        if constraint is None:
            reject("No constraint record found.")
            continue

        if not constraint.get("eligible"):
            reject("Scope is ineligible.")
            continue

        if constraint.get("status") != "record_present":
            reject("Spend authorization is blocked or unverified.")
            continue

        if constraint.get("remaining_capacity") == 0:
            reject("No remaining operational capacity.")
            continue

        ad_cap = constraint.get("max_spend_usd")

        if ad_cap is None or ad_cap <= 0:
            reject("No positive monetary spend cap is established.")
            continue

        if not meets_secondary_limit(metrics, request):
            reject(
                "Secondary metric evidence is missing or fails "
                "the requested threshold."
            )
            continue

        score = objective_score(
            metrics,
            request["objective"],
            request
        )

        if score is None or not math.isfinite(score):
            reject(
                f"Insufficient evidence for objective: "
                f"{request['objective']}."
            )
            continue

        scope_cap = constraint.get("scope_max_spend_usd")

        candidates.append({
            "ad_id": ad_id,
            "scope_id": scope_id,
            "score": score,
            "ad_cap": float(ad_cap),
            "scope_cap": (
                float(scope_cap)
                if scope_cap is not None
                else None
            ),
            "metrics": metrics
        })

    if not candidates:
        return {
            "allocations": [],
            "unallocated_budget_usd": round(budget, 2),
            "rejected_candidates": rejected,
            "status": "no_supported_candidates"
        }

    # Rank best-supported combinations first.
    candidates.sort(
        key=lambda item: (
            -item["score"],
            item["scope_id"],
            item["ad_id"]
        )
    )

    # Resolve shared scope caps.
    scope_caps = {}

    for candidate in candidates:
        scope_id = candidate["scope_id"]
        cap = candidate["scope_cap"]

        if cap is None:
            continue

        if scope_id not in scope_caps:
            scope_caps[scope_id] = cap
        else:
            scope_caps[scope_id] = min(
                scope_caps[scope_id],
                cap
            )

    scope_allocated = {}
    allocations = []
    remaining = budget

    # Greedy rank-and-fill allocation.
    for candidate in candidates:
        if remaining <= 0.000001:
            break

        scope_id = candidate["scope_id"]

        scope_remaining = (
            scope_caps[scope_id] - scope_allocated.get(scope_id, 0)
            if scope_id in scope_caps
            else remaining
        )

        amount = min(
            remaining,
            candidate["ad_cap"],
            scope_remaining
        )

        if amount <= 0.000001:
            continue

        allocations.append({
            "ad_id": candidate["ad_id"],
            "scope_id": scope_id,
            "amount_usd": round(amount, 2),
            "objective_score": round(candidate["score"], 6),
            "historical_metrics": candidate["metrics"]
        })

        remaining -= amount
        scope_allocated[scope_id] = (
            scope_allocated.get(scope_id, 0) + amount
        )

    allocated_total = sum(
        item["amount_usd"] for item in allocations
    )

    unallocated = round(
        max(0, budget - allocated_total),
        2
    )

    return {
        "allocations": allocations,
        "unallocated_budget_usd": unallocated,
        "rejected_candidates": rejected,
        "status": (
            "allocated"
            if allocations
            else "no_supported_candidates"
        )
    }
