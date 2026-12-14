
from comparison import (
    group_comparisons,
    _analyze_arm,
    _compare_arms,
    _assignment_assessment,
)


def make_item(
    delivery_id="delivery_01",
    ad_id="ad_01",
    impressions=1000,
    clicks=100,
    outcomes=10,
    definition="final deduplicated outcome",
):
    return {
        "delivery": {
            "delivery_id": delivery_id,
            "impressions": impressions,
            "clicks": clicks,
            "spend_usd": 50,
        },
        "scope": {
    "scope_id": "scope_01",
    "region": "Test Region",
    "eligible": True,
},
        "ad": {
            "ad_id": ad_id,
            "ad_copy": "Original copy",
            "cta": "Shop Now",
            "media_path": "video.mp4",
        },
        "outcomes": [
            {
                "event": "purchase",
                "stage": "outcome",
                "count": outcomes,
                "reported_on": "2026-01-01",
                "settles_on": None,
                "measurement_definition": definition,
            }
        ],
        "secondary": [],
        "ab_tests": [],
        "video_segments": [],
    }


def make_request():
    return {
        "success_event": "purchase",
        "as_of": "2026-01-31",
    }


def make_ab_record(
    comparison_id="test_01",
    arm_id="control",
    delivery_id="delivery_01",
    reported_on="2026-01-10",
):
    return {
        "comparison_id": comparison_id,
        "arm_id": arm_id,
        "delivery_id": delivery_id,
        "reported_on": reported_on,
        "assignment_method": "randomized assignment",
        "changed_element": "ad copy",
        "held_fixed": "CTA and media",
    }


def make_evidence(items):
    return {"deliveries": items}


def test_group_comparisons_creates_two_arms():
    item1 = make_item()
    item2 = make_item("delivery_02", "ad_02")

    item1["ab_tests"] = [make_ab_record()]
    item2["ab_tests"] = [
        make_ab_record(
            arm_id="treatment",
            delivery_id="delivery_02",
        )
    ]

    grouped = group_comparisons(
        make_evidence([item1, item2]),
        "2026-01-31",
    )

    assert len(grouped["test_01"]) == 2
    assert "control" in grouped["test_01"]
    assert "treatment" in grouped["test_01"]


def test_group_comparisons_excludes_future_reports():
    item = make_item()
    item["ab_tests"] = [
        make_ab_record(reported_on="2026-02-01")
    ]

    grouped = group_comparisons(
        make_evidence([item]),
        "2026-01-31",
    )

    assert len(grouped) == 0


def test_multiple_deliveries_do_not_pool_outcomes():
    request = make_request()

    item1 = make_item("delivery_01", outcomes=10)
    item2 = make_item("delivery_02", outcomes=20)

    result = _analyze_arm(
        [
            {"item": item1, "record": {}},
            {"item": item2, "record": {}},
        ],
        request,
        True,
    )

    assert result["primary_outcomes"] is None
    assert result["delivery_count"] == 2


def test_assignment_claim_is_not_proof_of_disjoint_cohorts():
    arm_records = {
        "control": {
            "delivery_01": {
                "record": {
                    "assignment_method": "randomized assignment"
                }
            }
        },
        "treatment": {
            "delivery_02": {
                "record": {
                    "assignment_method": "randomized assignment"
                }
            }
        },
    }

    result = _assignment_assessment(arm_records)

    assert result["randomized_claim"] is True
    assert result["disjoint_cohort_claim"] is False
    assert result["quality"] == "randomized_claim_only"


def test_compare_arms_rejects_missing_outcome_definitions():
    arms = {
        "control": {
            "primary_outcomes": 10,
            "outcome_definition": None,
            "outcome_definitions_compatible": True,
            "ctr_pct": 10,
        },
        "treatment": {
            "primary_outcomes": 15,
            "outcome_definition": None,
            "outcome_definitions_compatible": True,
            "ctr_pct": 12,
        },
    }

    assignment = {
        "quality": "randomized_claim_only",
        "contamination_flag": False,
    }

    treatment = {
        "creative_verification": "verified",
        "treatment_isolation": "single_variable",
    }

    result = _compare_arms(arms, assignment, treatment)

    assert result["outcome_comparable"] is False
    assert result["comparison_metric"] == "ctr_pct"
    assert result["causal_conclusion_supported"] is False


def test_compare_arms_rejects_conflicting_outcome_definitions():
    arms = {
        "control": {
            "primary_outcomes": 10,
            "outcome_definition": "first purchase",
            "outcome_definitions_compatible": True,
            "ctr_pct": 10,
        },
        "treatment": {
            "primary_outcomes": 15,
            "outcome_definition": "repeat purchase",
            "outcome_definitions_compatible": True,
            "ctr_pct": 12,
        },
    }

    assignment = {
        "quality": "randomized_claim_only",
        "contamination_flag": False,
    }

    treatment = {
        "creative_verification": "verified",
        "treatment_isolation": "single_variable",
    }

    result = _compare_arms(arms, assignment, treatment)

    assert result["outcome_comparable"] is False
    assert result["comparison_metric"] == "ctr_pct"
    assert result["causal_conclusion_supported"] is False
