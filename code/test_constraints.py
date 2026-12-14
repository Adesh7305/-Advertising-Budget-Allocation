
from evidence import EvidenceRetriever
from constraints import resolve_pair_limit, resolve_constraints


AS_OF = "2026-06-05"


def make_limit(
    limit_id="limit_01",
    scope_id="scope_01",
    ad_id="ad_01",
    max_spend=100,
    capacity=10,
    effective_on="2026-06-01",
    reported_on="2026-06-02",
    reason="test limit",
):
    return {
        "limit_id": limit_id,
        "scope_id": scope_id,
        "ad_id": ad_id,
        "max_spend_usd": max_spend,
        "remaining_capacity": capacity,
        "effective_on": effective_on,
        "reported_on": reported_on,
        "reason": reason,
    }


def inspect_real_constraints():
    retriever = EvidenceRetriever()

    try:
        evidence = retriever.retrieve(
            "case_01",
            "campaign_03",
            AS_OF,
        )

        constraints = resolve_constraints(evidence)

        print("CONSTRAINT RESOLUTION")
        print("=" * 60)

        for key, item in constraints.items():
            if item["status"] != "unverified":
                print(
                    key,
                    {
                        "status": item["status"],
                        "eligible": item["eligible"],
                        "max_spend_usd": item["max_spend_usd"],
                        "remaining_capacity": item["remaining_capacity"],
                        "reasons": item["reasons"],
                    },
                )

    finally:
        retriever.close()


def test_future_limits_are_ignored():
    limits = [
        make_limit(
            max_spend=50,
            effective_on="2026-06-06",
            reported_on="2026-06-02",
        ),
        make_limit(
            limit_id="limit_02",
            max_spend=70,
            effective_on="2026-06-01",
            reported_on="2026-06-06",
        ),
    ]

    result = resolve_pair_limit("scope_01", "ad_01", limits, AS_OF)

    assert result["status"] == "unverified"
    assert result["max_spend_usd"] is None


def test_latest_applicable_effective_limit_wins():
    limits = [
        make_limit(
            limit_id="old",
            max_spend=100,
            effective_on="2026-06-01",
            reported_on="2026-06-02",
        ),
        make_limit(
            limit_id="new",
            max_spend=60,
            effective_on="2026-06-04",
            reported_on="2026-06-04",
        ),
    ]

    result = resolve_pair_limit("scope_01", "ad_01", limits, AS_OF)

    assert result["max_spend_usd"] == 60
    assert result["limit_ids"] == ["new"]


def test_latest_reported_record_wins_for_same_effective_date():
    limits = [
        make_limit(
            limit_id="old_report",
            max_spend=100,
            effective_on="2026-06-01",
            reported_on="2026-06-02",
        ),
        make_limit(
            limit_id="new_report",
            max_spend=70,
            effective_on="2026-06-01",
            reported_on="2026-06-04",
        ),
    ]

    result = resolve_pair_limit("scope_01", "ad_01", limits, AS_OF)

    assert result["max_spend_usd"] == 70
    assert result["limit_ids"] == ["new_report"]


def test_zero_spend_or_capacity_blocks_pair():
    zero_spend = [
        make_limit(max_spend=0, capacity=10)
    ]

    zero_capacity = [
        make_limit(max_spend=100, capacity=0)
    ]

    spend_result = resolve_pair_limit(
        "scope_01", "ad_01", zero_spend, AS_OF
    )
    capacity_result = resolve_pair_limit(
        "scope_01", "ad_01", zero_capacity, AS_OF
    )

    assert spend_result["status"] == "blocked"
    assert capacity_result["status"] == "blocked"


def test_scope_and_ad_caps_use_stricter_limit():
    evidence = {
        "as_of": AS_OF,
        "scopes": [
            {
                "scope_id": "scope_01",
                "eligible": True,
                "max_spend_usd": 80,
            }
        ],
        "ads": [{"ad_id": "ad_01"}],
        "limits": [
            make_limit(max_spend=50)
        ],
    }

    result = resolve_constraints(evidence)
    pair = result[("ad_01", "scope_01")]

    assert pair["status"] == "record_present"
    assert pair["scope_max_spend_usd"] == 80
    assert pair["ad_max_spend_usd"] == 50
    assert pair["max_spend_usd"] == 50


def test_ineligible_scope_cannot_receive_budget():
    evidence = {
        "as_of": AS_OF,
        "scopes": [
            {
                "scope_id": "scope_01",
                "eligible": False,
                "max_spend_usd": 100,
            }
        ],
        "ads": [{"ad_id": "ad_01"}],
        "limits": [
            make_limit(max_spend=80)
        ],
    }

    result = resolve_constraints(evidence)
    pair = result[("ad_01", "scope_01")]

    assert pair["eligible"] is False
    assert pair["status"] == "ineligible"


def test_missing_ad_limit_can_use_verified_scope_cap():
    evidence = {
        "as_of": AS_OF,
        "scopes": [
            {
                "scope_id": "scope_01",
                "eligible": True,
                "max_spend_usd": 100,
            }
        ],
        "ads": [{"ad_id": "ad_01"}],
        "limits": [],
    }

    result = resolve_constraints(evidence)
    pair = result[("ad_01", "scope_01")]

    assert pair["status"] == "record_present"
    assert pair["max_spend_usd"] == 100
    assert pair["ad_max_spend_usd"] is None


def test_missing_all_spend_caps_is_unverified():
    evidence = {
        "as_of": AS_OF,
        "scopes": [
            {
                "scope_id": "scope_01",
                "eligible": True,
                "max_spend_usd": None,
            }
        ],
        "ads": [{"ad_id": "ad_01"}],
        "limits": [],
    }

    result = resolve_constraints(evidence)
    pair = result[("ad_01", "scope_01")]

    assert pair["status"] == "unverified"
    assert pair["max_spend_usd"] is None


if __name__ == "__main__":
    inspect_real_constraints()
