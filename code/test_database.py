
import csv
from pathlib import Path

from database import Database


PROJECT_DIR = Path(__file__).resolve().parent.parent

REQUESTS_FILE = (
    PROJECT_DIR / "dataset" / "sample_marketing_requests.csv"
)


def load_requests():
    with open(REQUESTS_FILE, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def inspect_database():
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

            print("\nDELIVERY:", delivery["delivery_id"])

            print("\nOUTCOMES:")
            for report in evidence["outcomes"]:
                print(
                    report["event"],
                    "| Count:", report["count"],
                    "| Status:", report["evidence_status"],
                )

            print("\nSECONDARY METRICS:")
            for report in evidence["secondary"]:
                print(
                    report["metric"],
                    "| Numerator:", report["numerator"],
                    "| Denominator:", report["denominator"],
                    "| Status:", report["evidence_status"],
                )

    finally:
        db.close()


def test_database_can_read_sample_case():
    assert REQUESTS_FILE.exists()

    requests = load_requests()
    assert len(requests) > 0

    request = requests[0]
    db = Database()

    try:
        deliveries = db.get_case_deliveries(
            request["case_id"],
            request["campaign_id"],
            request["as_of"],
        )

        assert isinstance(deliveries, list)

        for delivery in deliveries:
            assert delivery["delivery_id"]
            assert delivery["ad_id"]
            assert delivery["scope_id"]

    finally:
        db.close()


if __name__ == "__main__":
    inspect_database()
