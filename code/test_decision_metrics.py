
from evidence import EvidenceRetriever
from decision_metrics import (
    calculate_delivery_metrics,
    aggregate_metrics,
    select_primary_outcome,
)


AS_OF = "2026-06-05"
SUCCESS_EVENT = "fulfilled_order"


def make_item(
    delivery_id="delivery_01",
    ad_id="ad_01",
    scope_id="scope_01",
    spend=100,
    outcomes=None,
    secondary=None,
):
    """Build a minimal evidence item for metric tests."""
    return {
        "delivery": {
            "delivery_id": delivery_id,
            "spend_usd": spend,
            "impressions": 2000,
            "clicks": 100,
        },
        "ad": {"ad_id": ad_id},
        "scope": {
            "scope_id": scope_id,
            "region": "Boston",
            "eligible": True,
        },
        "outcomes": outcomes or [],
        "secondary": secondary or [],
    }


def make_outcome(count, reported_on="2026-06-03",
                 settles_on="2026-06-04",
                 definition="final unique qualifying outcomes"):
    return {
        "event": SUCCESS_EVENT,
        "stage": "outcome",
        "count": count,
        "reported_on": reported_on,
        "settles_on": settles_on,
        "measurement_definition": definition,
    }


def inspect_real_evidence():
    retriever = EvidenceRetriever()

    try:
        result = retriever.retrieve(
            case_id="case_01",
            campaign_id="campaign_03",
            as_of=AS_OF,
        )

        delivery_metrics = [
            calculate_delivery_metrics(
                item,
                SUCCESS_EVENT,
                AS_OF,
            )
            for item in result["deliveries"]
        ]

        aggregated = aggregate_metrics(delivery_metrics)

        print("\nDECISION METRICS")
        print("=" * 65)

        for value in aggregated.values():
            print("\n", value)

    finally:
        retriever.close()


def test_unsettled_primary_outcome_is_not_counted():
    item = make_item(
        outcomes=[
            make_outcome(
                count=15,
                settles_on="2026-06-10",
            )
        ]
    )

    result = calculate_delivery_metrics(item, SUCCESS_EVENT, AS_OF)

    assert result["primary_outcome_count"] is None
    assert result["cost_per_outcome"] is None


def test_latest_repeated_report_is_selected_not_added():
    reports = [
        make_outcome(count=5, reported_on="2026-06-02"),
        make_outcome(count=8, reported_on="2026-06-04"),
    ]

    selected = select_primary_outcome(reports, SUCCESS_EVENT, AS_OF)

    assert selected["count"] == 8


def test_conflicting_same_day_reports_are_ambiguous():
    reports = [
        make_outcome(count=8, reported_on="2026-06-04"),
        make_outcome(count=12, reported_on="2026-06-04"),
    ]

    selected = select_primary_outcome(reports, SUCCESS_EVENT, AS_OF)

    assert selected is None


def test_multiple_deliveries_do_not_assume_unique_cohorts():
    first = make_item(
        delivery_id="delivery_01",
        outcomes=[make_outcome(count=10)],
    )
    second = make_item(
        delivery_id="delivery_02",
        outcomes=[make_outcome(count=12)],
    )

    metrics = [
        calculate_delivery_metrics(first, SUCCESS_EVENT, AS_OF),
        calculate_delivery_metrics(second, SUCCESS_EVENT, AS_OF),
    ]

    aggregated = aggregate_metrics(metrics)
    result = aggregated[("ad_01", "scope_01")]

    assert result["primary_outcomes"] is None
    assert result["primary_outcome_aggregation_status"] == "unknown_cohort_overlap"


def test_single_delivery_can_use_confirmed_outcome():
    item = make_item(
        outcomes=[make_outcome(count=10)],
    )

    metrics = calculate_delivery_metrics(item, SUCCESS_EVENT, AS_OF)
    aggregated = aggregate_metrics([metrics])
    result = aggregated[("ad_01", "scope_01")]

    assert result["primary_outcomes"] == 10
    assert result["primary_outcome_aggregation_status"] == "single_delivery"
    assert result["cost_per_outcome"] == 10


if __name__ == "__main__":
    inspect_real_evidence()
