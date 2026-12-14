
from evidence import EvidenceRetriever


CASE_ID = "case_01"
CAMPAIGN_ID = "campaign_03"
AS_OF = "2026-06-05"


def retrieve_sample():
    retriever = EvidenceRetriever()
    try:
        return retriever.retrieve(CASE_ID, CAMPAIGN_ID, AS_OF)
    finally:
        retriever.close()


def test_campaign_brief_is_retrieved():
    result = retrieve_sample()

    assert result["campaign_id"] == CAMPAIGN_ID
    assert result["campaign_brief"]
    assert CAMPAIGN_ID in result["campaign_brief"]


def test_scopes_and_ads_are_retrieved():
    result = retrieve_sample()

    assert len(result["scopes"]) > 0
    assert len(result["ads"]) > 0

    assert all(scope["case_id"] == CASE_ID for scope in result["scopes"])
    assert all(ad["campaign_id"] == CAMPAIGN_ID for ad in result["ads"])


def test_deliveries_match_requested_case_and_campaign():
    result = retrieve_sample()

    scope_ids = {scope["scope_id"] for scope in result["scopes"]}
    ad_ids = {ad["ad_id"] for ad in result["ads"]}

    assert len(result["deliveries"]) > 0

    for item in result["deliveries"]:
        delivery = item["delivery"]

        assert delivery["scope_id"] in scope_ids
        assert delivery["ad_id"] in ad_ids

        assert item["scope"]["scope_id"] == delivery["scope_id"]
        assert item["ad"]["ad_id"] == delivery["ad_id"]


def test_future_deliveries_and_reports_are_excluded():
    result = retrieve_sample()

    for item in result["deliveries"]:
        delivery = item["delivery"]

        assert delivery["delivery_date"][:10] <= AS_OF

        for report in (
            item["outcomes"]
            + item["secondary"]
            + item["ab_tests"]
            + item["video_segments"]
        ):
            assert report["reported_on"][:10] <= AS_OF

    for limit in result["limits"]:
        assert limit["effective_on"][:10] <= AS_OF
        assert limit["reported_on"][:10] <= AS_OF


def test_evidence_statuses_are_consistent():
    result = retrieve_sample()

    for item in result["deliveries"]:
        for report in item["outcomes"]:
            expected = (
                "unsettled"
                if report["settles_on"] and report["settles_on"] > AS_OF
                else "available"
            )
            assert report["evidence_status"] == expected

        for report in item["secondary"]:
            if report["settles_on"] and report["settles_on"] > AS_OF:
                expected = "unsettled"
            elif (
                report["numerator"] is None
                or report["denominator"] is None
                or report["denominator"] <= 0
                or report["numerator"] < 0
            ):
                expected = "unknown"
            else:
                expected = "available"

            assert report["evidence_status"] == expected


def test_unknown_campaign_brief_raises_error():
    retriever = EvidenceRetriever()

    try:
        try:
            retriever.retrieve(
                case_id=CASE_ID,
                campaign_id="campaign_does_not_exist",
                as_of=AS_OF,
            )
        except ValueError as error:
            assert "No campaign brief found" in str(error)
        else:
            raise AssertionError("Expected ValueError for missing campaign brief")
    finally:
        retriever.close()


if __name__ == "__main__":
    result = retrieve_sample()

    print("\nUNIFIED EVIDENCE REPORT")
    print("=" * 65)
    print("Scopes:", len(result["scopes"]))
    print("Campaign ads:", len(result["ads"]))
    print("Deliveries:", len(result["deliveries"]))
    print("Spend limit records:", len(result["limits"]))

    for item in result["deliveries"]:
        delivery = item["delivery"]

        print("\nDelivery:", delivery["delivery_id"])
        print("Ad:", item["ad"]["ad_id"])
        print("Region:", item["scope"]["region"])
        print("Eligible:", item["scope"]["eligible"])
        print("Outcome reports:", len(item["outcomes"]))
        print("Secondary reports:", len(item["secondary"]))
        print("A/B test records:", len(item["ab_tests"]))
        print("Video segments:", len(item["video_segments"]))
