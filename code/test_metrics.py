
import csv
from pathlib import Path

from database import Database
from metrics import (
    safe_divide,
    latest_available_report,
    calculate_delivery_metrics,
)


PROJECT_DIR = Path(__file__).resolve().parent.parent
REQUESTS_FILE = PROJECT_DIR / "dataset" / "sample_marketing_requests.csv"


def load_requests():
    with open(REQUESTS_FILE, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def inspect_metrics():
    requests = load_requests()
    request = requests[0]
    db = Database()

    try:
        deliveries = db.get_case_deliveries(
            request["case_id"],
            request["campaign_id"],
            request["as_of"],
        )

        for delivery in deliveries:
            evidence = db.get_delivery_evidence(
                delivery["delivery_id"],
                request["as_of"],
            )

            metrics = calculate_delivery_metrics(
                delivery,
                evidence,
                request["success_event"],
            )

            print("\n" + "=" * 55)
            print("DELIVERY:", metrics["delivery_id"])
            print("AD:", metrics["ad_id"])
            print("CTR:", metrics["ctr_pct"])
            print("SUCCESS EVENT:", metrics["success_event"])
            print("PRIMARY OUTCOMES:", metrics["primary_outcome_count"])
            print("COST PER PRIMARY OUTCOME:",
                  metrics["cost_per_primary_outcome"])
            print("SECONDARY METRICS:",
                  metrics["secondary_metrics_pct"])

    finally:
        db.close()


def test_safe_divide():
    assert safe_divide(10, 2) == 5
    assert safe_divide(10, 0) is None
    assert safe_divide(None, 2) is None
    assert safe_divide(10, None) is None


def test_latest_available_report_selects_latest():
    reports = [
        {
            "reported_on": "2026-06-01",
            "evidence_status": "available",
            "count": 5,
        },
        {
            "reported_on": "2026-06-03",
            "evidence_status": "available",
            "count": 8,
        },
        {
            "reported_on": "2026-06-04",
            "evidence_status": "unsettled",
            "count": 20,
        },
    ]

    result = latest_available_report(reports, "event")

    assert result["count"] == 8


def test_latest_available_report_returns_none_when_empty():
    assert latest_available_report([], "event") is None

    reports = [
        {
            "reported_on": "2026-06-01",
            "evidence_status": "unsettled",
            "count": 5,
        }
    ]

    assert latest_available_report(reports, "event") is None


def test_calculate_delivery_metrics():
    delivery = {
        "delivery_id": "delivery_test",
        "scope_id": "scope_test",
        "region": "Boston",
        "ad_id": "ad_test",
        "spend_usd": 100,
        "impressions": 2000,
        "clicks": 100,
    }

    evidence = {
        "outcomes": [
            {
                "event": "fulfilled_order",
                "count": 10,
                "reported_on": "2026-06-02",
                "evidence_status": "available",
            }
        ],
        "secondary": [
            {
                "metric": "uninstall_rate",
                "numerator": 2,
                "denominator": 20,
                "reported_on": "2026-06-02",
                "evidence_status": "available",
            }
        ],
    }

    result = calculate_delivery_metrics(
        delivery,
        evidence,
        "fulfilled_order",
    )

    assert result["ctr_pct"] == 5
    assert result["primary_outcome_count"] == 10
    assert result["cost_per_primary_outcome"] == 10
    assert result["secondary_metrics_pct"]["uninstall_rate"] == 10


def test_missing_primary_outcome_returns_none():
    delivery = {
        "delivery_id": "delivery_test",
        "scope_id": "scope_test",
        "region": "Boston",
        "ad_id": "ad_test",
        "spend_usd": 100,
        "impressions": 2000,
        "clicks": 100,
    }

    evidence = {
        "outcomes": [],
        "secondary": [],
    }

    result = calculate_delivery_metrics(
        delivery,
        evidence,
        "fulfilled_order",
    )

    assert result["primary_outcome_count"] is None
    assert result["cost_per_primary_outcome"] is None


if __name__ == "__main__":
    inspect_metrics()
