
import csv
import math
from datetime import date
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REQUEST_FILE = PROJECT_ROOT / "dataset" / "marketing_requests.csv"

VALID_OBJECTIVES = {
    "cost_per_outcome",
    "max_confirmed_outcomes",
    "net_value",
}

VALID_SECONDARY_OPERATORS = {"<=", ">="}

REQUIRED_FIELDS = {
    "case_id",
    "campaign_id",
    "question",
    "as_of",
    "decision_deadline",
    "budget_usd",
    "objective",
    "success_event",
    "secondary_metric",
    "secondary_operator",
    "secondary_limit_pct",
}

OPTIONAL_NUMERIC_FIELDS = {
    "outcome_value_usd",
    "incentive_cost_usd",
}


def parse_optional_number(value, field_name):
    """Convert an optional numeric value to float or None."""
    if value is None or str(value).strip() == "":
        return None

    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be numeric or empty")

    if not math.isfinite(number):
        raise ValueError(f"{field_name} must be finite")

    return number


def parse_date(value, field_name):
    """Validate and return an ISO date string."""
    try:
        parsed = date.fromisoformat(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be a valid YYYY-MM-DD date")

    return parsed.isoformat()


def parse_request(row):
    """Normalize and validate one marketing request."""
    request = {
        key: (
            None if value is None else str(value).strip()
        )
        for key, value in row.items()
    }

    for field in REQUIRED_FIELDS:
        if not request.get(field):
            raise ValueError(f"Missing required field: {field}")

    request["as_of"] = parse_date(request["as_of"], "as_of")
    request["decision_deadline"] = parse_date(
        request["decision_deadline"],
        "decision_deadline",
    )

    if request["decision_deadline"] < request["as_of"]:
        raise ValueError("decision_deadline cannot be earlier than as_of")

    if request["objective"] not in VALID_OBJECTIVES:
        raise ValueError(
            f"Unsupported objective: {request['objective']}"
        )

    if request["secondary_operator"] not in VALID_SECONDARY_OPERATORS:
        raise ValueError(
            f"Unsupported secondary operator: {request['secondary_operator']}"
        )

    try:
        budget = float(request["budget_usd"])
    except (TypeError, ValueError):
        raise ValueError("budget_usd must be numeric")

    if not math.isfinite(budget) or budget < 0:
        raise ValueError("budget_usd must be finite and non-negative")

    request["budget_usd"] = budget

    request["secondary_limit_pct"] = parse_optional_number(
        request["secondary_limit_pct"],
        "secondary_limit_pct",
    )

    if request["secondary_limit_pct"] < 0:
        raise ValueError("secondary_limit_pct cannot be negative")

    for field in OPTIONAL_NUMERIC_FIELDS:
        request[field] = parse_optional_number(
            request.get(field),
            field,
        )

    return request


def load_requests(path=DEFAULT_REQUEST_FILE):
    """Load and validate all requests from a CSV file."""
    requests = []

    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("Request CSV has no header")

        missing_fields = REQUIRED_FIELDS - set(reader.fieldnames)

        if missing_fields:
            raise ValueError(
                f"Request CSV missing columns: {sorted(missing_fields)}"
            )

        for row_number, row in enumerate(reader, start=2):
            try:
                requests.append(parse_request(row))
            except ValueError as error:
                raise ValueError(
                    f"Invalid request at CSV row {row_number}: {error}"
                ) from error

    case_ids = [request["case_id"] for request in requests]

    if len(case_ids) != len(set(case_ids)):
        raise ValueError("Duplicate case_id values found")

    return requests


def get_request_by_case_id(case_id, requests=None):
    """Find one request by its case ID."""
    if requests is None:
        requests = load_requests()

    for request in requests:
        if request["case_id"] == case_id:
            return request

    raise KeyError(f"Request not found: {case_id}")
