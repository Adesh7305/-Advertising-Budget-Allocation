
from aggregate import aggregate_by_ad_and_scope


def make_delivery(
    ad_id="ad_01",
    scope_id="scope_01",
    spend=50,
    impressions=1000,
    clicks=100,
    outcomes=10,
):
    return {
        "ad_id": ad_id,
        "scope_id": scope_id,
        "spend_usd": spend,
        "impressions": impressions,
        "clicks": clicks,
        "primary_outcome_count": outcomes,
    }


def test_single_delivery_uses_confirmed_outcomes():
    result = aggregate_by_ad_and_scope([
        make_delivery()
    ])

    metrics = result[("ad_01", "scope_01")]

    assert metrics["primary_outcomes"] == 10
    assert metrics["primary_outcome_aggregation_status"] == "single_delivery"
    assert metrics["cost_per_outcome"] == 5


def test_multiple_deliveries_do_not_sum_primary_outcomes():
    result = aggregate_by_ad_and_scope([
        make_delivery(outcomes=10),
        make_delivery(spend=40, outcomes=8),
    ])

    metrics = result[("ad_01", "scope_01")]

    assert metrics["delivery_count"] == 2
    assert metrics["primary_outcomes"] is None
    assert metrics["cost_per_outcome"] is None
    assert metrics["primary_outcome_aggregation_status"] == "unknown_cohort_overlap"


def test_additive_metrics_are_still_aggregated():
    result = aggregate_by_ad_and_scope([
        make_delivery(spend=50, impressions=1000, clicks=100),
        make_delivery(spend=40, impressions=500, clicks=50),
    ])

    metrics = result[("ad_01", "scope_01")]

    assert metrics["spend_usd"] == 90
    assert metrics["impressions"] == 1500
    assert metrics["clicks"] == 150
    assert metrics["ctr_pct"] == 10


def test_missing_primary_outcome_remains_unknown():
    result = aggregate_by_ad_and_scope([
        make_delivery(outcomes=None)
    ])

    metrics = result[("ad_01", "scope_01")]

    assert metrics["primary_outcomes"] is None
    assert metrics["cost_per_outcome"] is None
    assert metrics["missing_primary_deliveries"] == 1


def test_different_ads_and_scopes_are_separate_groups():
    result = aggregate_by_ad_and_scope([
        make_delivery(ad_id="ad_01", scope_id="scope_01"),
        make_delivery(ad_id="ad_02", scope_id="scope_01"),
        make_delivery(ad_id="ad_01", scope_id="scope_02"),
    ])

    assert len(result) == 3


def test_zero_impressions_produces_unknown_ctr():
    result = aggregate_by_ad_and_scope([
        make_delivery(impressions=0, clicks=0)
    ])

    metrics = result[("ad_01", "scope_01")]

    assert metrics["ctr_pct"] is None


def test_zero_outcomes_does_not_produce_cost_per_outcome():
    result = aggregate_by_ad_and_scope([
        make_delivery(outcomes=0)
    ])

    metrics = result[("ad_01", "scope_01")]

    assert metrics["primary_outcomes"] == 0
    assert metrics["cost_per_outcome"] is None
