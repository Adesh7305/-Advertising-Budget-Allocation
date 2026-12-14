
from pathlib import Path
import re

from database import Database


class EvidenceRetriever:

    def __init__(self):
        self.db = Database()
        self.campaign_briefs = self.load_campaign_briefs()

    # --------------------------------------------------
    # LOAD CAMPAIGN BRIEFS
    # --------------------------------------------------

    def load_campaign_briefs(self):

        brief_dir = (
            Path(__file__).resolve().parent.parent
            / "dataset"
            / "campaign_briefs"
        )

        briefs = {}

        for path in brief_dir.glob("*.md"):

            content = path.read_text(encoding="utf-8")

            match = re.search(
                r"\*\*Campaign ID\*\*\s*`(campaign_\d+)`",
                content,
                re.IGNORECASE
            )

            if match is None:
                raise ValueError(
                    f"Campaign ID not found in {path.name}"
                )

            campaign_id = match.group(1)

            if campaign_id in briefs:
                raise ValueError(
                    f"Duplicate brief found for {campaign_id}"
                )

            briefs[campaign_id] = content

        return briefs

    # --------------------------------------------------
    # RETRIEVE EVIDENCE
    # --------------------------------------------------

    def retrieve(self, case_id, campaign_id, as_of):

        # Campaign brief
        campaign_brief = self.campaign_briefs.get(campaign_id)

        if campaign_brief is None:
            raise ValueError(
                f"No campaign brief found for {campaign_id}"
            )

        # Campaign scopes
        scopes = self.db.fetch_all(
            "case_scopes",
            """
            SELECT *
            FROM case_scopes
            WHERE case_id = ?
            """,
            (case_id,)
        )

        scopes_by_id = {
            scope["scope_id"]: scope
            for scope in scopes
        }

        scope_ids = set(scopes_by_id.keys())

        # Campaign ads
        ads = self.db.fetch_all(
            "ads",
            """
            SELECT *
            FROM ads
            WHERE campaign_id = ?
            """,
            (campaign_id,)
        )

        ads_by_id = {
            ad["ad_id"]: ad
            for ad in ads
        }

        ad_ids = set(ads_by_id.keys())

        # Historical deliveries
        deliveries = self.db.fetch_all(
            "delivery_report",
            """
            SELECT *
            FROM delivery_report
            WHERE date(delivery_date) <= date(?)
            """,
            (as_of,)
        )

        relevant = []

        for delivery in deliveries:

            scope = scopes_by_id.get(delivery["scope_id"])
            ad = ads_by_id.get(delivery["ad_id"])

            if scope is None or ad is None:
                continue

            # Outcome reports
            outcomes = self.db.fetch_all(
                "outcome_reports",
                """
                SELECT *
                FROM outcome_reports
                WHERE delivery_id = ?
                  AND date(reported_on) <= date(?)
                ORDER BY reported_on
                """,
                (delivery["delivery_id"], as_of)
            )

            # Secondary reports
            secondary = self.db.fetch_all(
                "secondary_reports",
                """
                SELECT *
                FROM secondary_reports
                WHERE delivery_id = ?
                  AND date(reported_on) <= date(?)
                ORDER BY reported_on
                """,
                (delivery["delivery_id"], as_of)
            )

            # A/B test information
            ab_tests = self.db.fetch_all(
                "ab_tests",
                """
                SELECT *
                FROM ab_tests
                WHERE delivery_id = ?
                  AND date(reported_on) <= date(?)
                """,
                (delivery["delivery_id"], as_of)
            )

            # Video segment information
            video_segments = self.db.fetch_all(
                "video_segment_metrics",
                """
                SELECT *
                FROM video_segment_metrics
                WHERE delivery_id = ?
                  AND date(reported_on) <= date(?)
                ORDER BY segment_start_ms
                """,
                (delivery["delivery_id"], as_of)
            )

            # Mark outcome settlement status
            for report in outcomes:

                settlement = report["settles_on"]

                report["evidence_status"] = (
                    "unsettled"
                    if settlement and settlement > as_of
                    else "available"
                )

            # Mark secondary evidence status
            for report in secondary:

                settlement = report["settles_on"]

                if settlement and settlement > as_of:
                    status = "unsettled"

                elif (
                    report["numerator"] is None
                    or report["denominator"] is None
                    or report["denominator"] <= 0
                    or report["numerator"] < 0
                ):
                    status = "unknown"

                else:
                    status = "available"

                report["evidence_status"] = status

            relevant.append({
                "scope": scope,
                "ad": ad,
                "delivery": delivery,
                "outcomes": outcomes,
                "secondary": secondary,
                "ab_tests": ab_tests,
                "video_segments": video_segments
            })

        # Retrieve limits independently of historical deliveries
        limits = []

        if scope_ids and ad_ids:

            scope_placeholders = ",".join(
                "?" for _ in scope_ids
            )

            ad_placeholders = ",".join(
                "?" for _ in ad_ids
            )

            query = f"""
                SELECT *
                FROM ad_limits
                WHERE scope_id IN ({scope_placeholders})
                AND ad_id IN ({ad_placeholders})
                AND date(effective_on) <= date(?)
                AND date(reported_on) <= date(?)
                ORDER BY reported_on DESC
            """

            params = (
                tuple(scope_ids)
                + tuple(ad_ids)
                + (as_of, as_of)
            )

            limits = self.db.fetch_all(
                "ad_limits",
                query,
                params
            )
        return {
            "case_id": case_id,
            "campaign_id": campaign_id,
            "as_of": as_of,
            "campaign_brief": campaign_brief,
            "scopes": scopes,
            "ads": ads,
            "deliveries": relevant,
            "limits": limits
        }

    # --------------------------------------------------
    # CLOSE DATABASE CONNECTIONS
    # --------------------------------------------------

    def close(self):
        self.db.close()
