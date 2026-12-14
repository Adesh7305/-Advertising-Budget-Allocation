
import sqlite3
from pathlib import Path


class Database:

    def __init__(self):
        self.dataset_dir = (
            Path(__file__).resolve().parent.parent / "dataset"
        )

        self.connections = {}

        databases = [
            "ads",
            "case_scopes",
            "delivery_report",
            "outcome_reports",
            "secondary_reports",
            "ad_limits",
            "ab_tests",
            "video_segment_metrics"
        ]

        for name in databases:
            db_path = self.dataset_dir / f"{name}.sqlite"

            conn = sqlite3.connect(
                f"file:{db_path.as_posix()}?mode=ro",
                uri=True
            )

            conn.row_factory = sqlite3.Row
            self.connections[name] = conn

    def fetch_all(self, database, query, params=()):
        conn = self.connections[database]

        rows = conn.execute(query, params).fetchall()

        return [dict(row) for row in rows]

    def get_case_deliveries(self, case_id, campaign_id, as_of):

        scopes = self.fetch_all(
            "case_scopes",
            """
            SELECT *
            FROM case_scopes
            WHERE case_id = ?
            """,
            (case_id,)
        )

        eligible_scope_ids = {
            row["scope_id"]
            for row in scopes
        }

        deliveries = self.fetch_all(
            "delivery_report",
            """
            SELECT *
            FROM delivery_report
            WHERE date(delivery_date) <= date(?)
            """,
            (as_of,)
        )

        ads = self.fetch_all(
            "ads",
            """
            SELECT *
            FROM ads
            WHERE campaign_id = ?
            """,
            (campaign_id,)
        )

        ads_by_id = {
            row["ad_id"]: row
            for row in ads
        }

        scopes_by_id = {
            row["scope_id"]: row
            for row in scopes
        }

        results = []

        for delivery in deliveries:

            scope = scopes_by_id.get(delivery["scope_id"])
            ad = ads_by_id.get(delivery["ad_id"])

            if scope is None or ad is None:
                continue

            results.append({
                **scope,
                **delivery,
                "ad_copy": ad["ad_copy"],
                "cta": ad["cta"],
                "media_path": ad["media_path"],
                "brand": ad["brand"]
            })

        return results


    def get_delivery_evidence(self, delivery_id, as_of):

        outcomes = self.fetch_all(
            "outcome_reports",
            """
            SELECT *
            FROM outcome_reports
            WHERE delivery_id = ?
              AND date(reported_on) <= date(?)
            ORDER BY reported_on
            """,
            (delivery_id, as_of)
        )

        secondary = self.fetch_all(
            "secondary_reports",
            """
            SELECT *
            FROM secondary_reports
            WHERE delivery_id = ?
              AND date(reported_on) <= date(?)
            ORDER BY reported_on
            """,
            (delivery_id, as_of)
        )

        # Classify evidence without treating unknown values as zero.
        for report in outcomes:
            settlement_date = report["settles_on"]

            if settlement_date and settlement_date > as_of:
                report["evidence_status"] = "unsettled"
            else:
                report["evidence_status"] = "available"

        for report in secondary:
            settlement_date = report["settles_on"]

            if settlement_date and settlement_date > as_of:
                report["evidence_status"] = "unsettled"
            elif (
                report["numerator"] is None
                or report["denominator"] is None
                or report["denominator"] == 0
            ):
                report["evidence_status"] = "unknown"
            else:
                report["evidence_status"] = "available"

        return {
            "outcomes": outcomes,
            "secondary": secondary
        }

    def close(self):
        for conn in self.connections.values():
            conn.close()
