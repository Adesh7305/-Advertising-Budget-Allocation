
from allocation import (
    allocate_budget,
    objective_score,
    meets_secondary_limit,
)


def make_request(
    budget=180,
    objective="cost_per_outcome",
    secondary_metric="seven_day_uninstall_rate",
    operator="<=",
    limit=10,
):
    return {
        "budget_usd": budget,
        "objective": objective,
        "secondary_metric": secondary_metric,
        "secondary_operator": operator,
        "secondary_limit_pct": limit,
    }


def make_metrics(
    cost=10,
    ctr=2,
    secondary_value=5,
    outcomes=10,
    spend=50,
):
    return {
        "cost_per_outcome": cost,
        "ctr_pct": ctr,
        "primary_outcomes": outcomes,
        "spend_usd": spend,
        "secondary_metrics": {
            "seven_day_uninstall_rate_7d": {
                "value_pct": secondary_value,
            }
        },
    }


def make_constraint(
    eligible=True,
    status="record_present",
    ad_cap=100,
    scope_cap=120,
    capacity=10,
):
    return {
        "eligible": eligible,
        "status": status,
        "max_spend_usd": ad_cap,
        "scope_max_spend_usd": scope_cap,
        "remaining_capacity": capacity,
    }


def test_objective_score_cost_per_outcome():
    metrics = make_metrics(cost=5)

    score = objective_score(
        metrics,
        "cost_per_outcome",
        make_request(),
    )

    assert score == 0.2


def test_objective_score_net_value():
    metrics = make_metrics(
        outcomes=10,
        spend=50,
    )

    request = {
        "outcome_value_usd": 20,
        "incentive_cost_usd": 2,
    }

    score = objective_score(metrics, "net_value", request)

    # (10 * (20 - 2) - 50) / 50 = 2.6
    assert score == 2.6


def test_secondary_limit_rejects_failing_candidate():
    metrics = make_metrics(secondary_value=15)
    request = make_request(limit=10)

    assert meets_secondary_limit(metrics, request) is False


def test_secondary_limit_rejects_missing_evidence():
    metrics = make_metrics()
    metrics["secondary_metrics"] = {}

    assert meets_secondary_limit(metrics, make_request()) is False


def test_allocator_ranks_and_respects_caps():
    request = make_request(budget=180)

    metrics = {
        ("ad_A", "scope_1"): make_metrics(cost=6),
        ("ad_B", "scope_1"): make_metrics(cost=9),
        ("ad_C", "scope_1"): make_metrics(
            cost=5,
            secondary_value=15,
        ),
    }

    constraints = {
        ("ad_A", "scope_1"): make_constraint(
            ad_cap=60,
            scope_cap=120,
        ),
        ("ad_B", "scope_1"): make_constraint(
            ad_cap=100,
            scope_cap=120,
        ),
        ("ad_C", "scope_1"): make_constraint(
            ad_cap=100,
            scope_cap=120,
        ),
    }

    result = allocate_budget(request, metrics, constraints)

    allocations = result["allocations"]

    assert [item["ad_id"] for item in allocations] == [
        "ad_A",
        "ad_B",
    ]

    assert [item["amount_usd"] for item in allocations] == [
        60,
        60,
    ]

    assert result["unallocated_budget_usd"] == 60

    # ad_C should be rejected because it fails the secondary threshold.
    rejected_ids = {
        item["ad_id"] for item in result["rejected_candidates"]
    }
    assert "ad_C" in rejected_ids


def test_shared_scope_cap_is_not_exceeded():
    request = make_request(budget=180)

    metrics = {
        ("ad_A", "scope_1"): make_metrics(cost=5),
        ("ad_B", "scope_1"): make_metrics(cost=10),
    }

    constraints = {
        ("ad_A", "scope_1"): make_constraint(
            ad_cap=100,
            scope_cap=120,
        ),
        ("ad_B", "scope_1"): make_constraint(
            ad_cap=100,
            scope_cap=120,
        ),
    }

    result = allocate_budget(request, metrics, constraints)

    total = sum(item["amount_usd"] for item in result["allocations"])

    assert total == 120
    assert result["allocations"][0]["amount_usd"] == 100
    assert result["allocations"][1]["amount_usd"] == 20


def test_ineligible_candidate_is_rejected():
    request = make_request()

    metrics = {
        ("ad_A", "scope_1"): make_metrics(),
    }

    constraints = {
        ("ad_A", "scope_1"): make_constraint(eligible=False),
    }

    result = allocate_budget(request, metrics, constraints)

    assert result["allocations"] == []
    assert result["status"] == "no_supported_candidates"
    assert result["rejected_candidates"][0]["reason"] == (
        "Scope is ineligible."
    )


def test_unverified_candidate_is_rejected():
    request = make_request()

    metrics = {
        ("ad_A", "scope_1"): make_metrics(),
    }

    constraints = {
        ("ad_A", "scope_1"): make_constraint(
            status="unverified",
        ),
    }

    result = allocate_budget(request, metrics, constraints)

    assert result["allocations"] == []
    assert len(result["rejected_candidates"]) == 1


def test_missing_spend_cap_is_rejected():
    request = make_request()

    metrics = {
        ("ad_A", "scope_1"): make_metrics(),
    }

    constraints = {
        ("ad_A", "scope_1"): make_constraint(ad_cap=None),
    }

    result = allocate_budget(request, metrics, constraints)

    assert result["allocations"] == []
    assert len(result["rejected_candidates"]) == 1


def test_budget_is_conserved():
    request = make_request(budget=175)

    metrics = {
        ("ad_A", "scope_1"): make_metrics(cost=5),
        ("ad_B", "scope_2"): make_metrics(cost=10),
    }

    constraints = {
        ("ad_A", "scope_1"): make_constraint(
            ad_cap=60,
            scope_cap=60,
        ),
        ("ad_B", "scope_2"): make_constraint(
            ad_cap=40,
            scope_cap=40,
        ),
    }

    result = allocate_budget(request, metrics, constraints)

    allocated = sum(
        item["amount_usd"]
        for item in result["allocations"]
    )

    assert round(
        allocated + result["unallocated_budget_usd"], 2
    ) == 175


def test_zero_budget_produces_no_allocations():
    result = allocate_budget(
        make_request(budget=0),
        {},
        {},
    )

    assert result["allocations"] == []
    assert result["unallocated_budget_usd"] == 0
    assert result["status"] == "no_budget"


if __name__ == "__main__":
    request = make_request(budget=180)

    metrics = {
        ("ad_A", "scope_1"): make_metrics(cost=6),
        ("ad_B", "scope_1"): make_metrics(cost=9),
        ("ad_C", "scope_1"): make_metrics(
            cost=5,
            secondary_value=15,
        ),
    }

    constraints = {
        ("ad_A", "scope_1"): make_constraint(ad_cap=60),
        ("ad_B", "scope_1"): make_constraint(ad_cap=100),
        ("ad_C", "scope_1"): make_constraint(ad_cap=100),
    }

    print(allocate_budget(request, metrics, constraints))
