
from request import (
    load_requests,
    parse_request,
    get_request_by_case_id,
)


def make_request(**overrides):
    request = {
        "case_id": "case_test",
        "campaign_id": "campaign_01",
        "question": "Test marketing request",
        "as_of": "2026-06-05",
        "decision_deadline": "2026-06-10",
        "budget_usd": "125",
        "objective": "cost_per_outcome",
        "success_event": "confirmed_eligible_gift_claim",
        "outcome_value_usd": "",
        "incentive_cost_usd": "",
        "secondary_metric": "return_rate",
        "secondary_operator": "<=",
        "secondary_limit_pct": "8",
    }

    request.update(overrides)
    return request


def test_load_all_marketing_requests():
    requests = load_requests()

    assert len(requests) == 500
    assert len({item["case_id"] for item in requests}) == 500


def test_parse_request_converts_numeric_fields():
    request = parse_request(make_request())

    assert request["budget_usd"] == 125.0
    assert request["secondary_limit_pct"] == 8.0
    assert request["outcome_value_usd"] is None
    assert request["incentive_cost_usd"] is None


def test_parse_request_preserves_question():
    question = "Which creative should receive the next budget?"
    request = parse_request(make_request(question=question))

    assert request["question"] == question


def test_parse_request_accepts_all_objectives():
    for objective in (
        "cost_per_outcome",
        "max_confirmed_outcomes",
        "net_value",
    ):
        request = parse_request(make_request(objective=objective))
        assert request["objective"] == objective


def test_parse_request_rejects_invalid_objective():
    try:
        parse_request(make_request(objective="maximize_clicks"))
    except ValueError as error:
        assert "Unsupported objective" in str(error)
    else:
        raise AssertionError("Expected invalid objective to be rejected")


def test_parse_request_rejects_invalid_operator():
    try:
        parse_request(make_request(secondary_operator="!="))
    except ValueError as error:
        assert "Unsupported secondary operator" in str(error)
    else:
        raise AssertionError("Expected invalid operator to be rejected")


def test_parse_request_rejects_negative_budget():
    try:
        parse_request(make_request(budget_usd="-10"))
    except ValueError as error:
        assert "non-negative" in str(error)
    else:
        raise AssertionError("Expected negative budget to be rejected")


def test_parse_request_rejects_invalid_date():
    try:
        parse_request(make_request(as_of="05-06-2026"))
    except ValueError as error:
        assert "YYYY-MM-DD" in str(error)
    else:
        raise AssertionError("Expected invalid date to be rejected")


def test_parse_request_rejects_deadline_before_as_of():
    try:
        parse_request(
            make_request(
                as_of="2026-06-10",
                decision_deadline="2026-06-05",
            )
        )
    except ValueError as error:
        assert "earlier than as_of" in str(error)
    else:
        raise AssertionError("Expected invalid date order to be rejected")


def test_get_request_by_case_id():
    requests = load_requests()
    expected = requests[0]

    result = get_request_by_case_id(
        expected["case_id"],
        requests,
    )

    assert result == expected


def test_unknown_case_id_raises_error():
    try:
        get_request_by_case_id("case_does_not_exist", [])
    except KeyError:
        pass
    else:
        raise AssertionError("Expected unknown case ID to raise KeyError")


if __name__ == "__main__":
    requests = load_requests()

    print("Loaded requests:", len(requests))
    print("\nFirst request:")

    for key, value in requests[0].items():
        print(f"{key}: {value}")
