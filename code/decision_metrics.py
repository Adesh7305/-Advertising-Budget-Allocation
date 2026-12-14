
from collections import defaultdict


def safe_divide(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def is_settled(report, as_of):
    settles_on = report.get("settles_on")
    return settles_on is None or settles_on <= as_of


def outcome_quality(report):
    """
    Rank outcome reports by measurement quality.
    Higher scores indicate stronger evidence.
    """
    definition = (report.get("measurement_definition") or "").lower()

    # Explicitly weaker or incomplete reporting
    weak_terms = (
        "operational dashboard",
        "rolling ",
        "pending ",
        "qualification review still open",
        "repeated household submissions",
        "includes repeated"
    )

    if any(term in definition for term in weak_terms):
        return 0

    # Explicit signed replacement is strongest
    if "signed review replacing" in definition:
        return 5

    if "signed" in definition and "reconciliation" in definition:
        return 4

    if (
        "final unique qualifying outcomes" in definition
        or "final attributed outcome" in definition
        or "deduplicated" in definition
    ):
        return 3

    if "complete" in definition and "cohort" in definition:
        return 2

    # A single report with no definition may still be usable.
    if not definition:
        return 1

    return 1


def select_primary_outcome(reports, success_event, as_of):
    """
    Select the strongest available outcome-stage report.

    Do not assume the newest report is the best report.
    """
    candidates = [
        report
        for report in reports
        if report.get("event") == success_event
        and report.get("stage") == "outcome"
        and report.get("reported_on") is not None
        and report["reported_on"] <= as_of
    ]

    if not candidates:
        return None

    # A report that is explicitly weak cannot establish outcomes.
    ranked = [
        (outcome_quality(report), report)
        for report in candidates
    ]

    best_quality = max(score for score, _ in ranked)

    if best_quality == 0:
        return None

    best_reports = [
        report
        for score, report in ranked
        if score == best_quality
    ]

    # Select the latest report at the strongest evidence level.
    latest_date = max(
        report["reported_on"]
        for report in best_reports
    )

    latest_reports = [
        report
        for report in best_reports
        if report["reported_on"] == latest_date
    ]

    # Conflicting reports at the same evidence level/date are unknown.
    counts = {
        report.get("count")
        for report in latest_reports
    }

    if len(counts) > 1:
        return None

    return latest_reports[0]


def calculate_delivery_metrics(item, success_event, as_of):

    delivery = item["delivery"]

    ctr = safe_divide(
        delivery["clicks"],
        delivery["impressions"]
    )

    if ctr is not None:
        ctr *= 100

    # Primary outcome
    primary_report = select_primary_outcome(
        item["outcomes"],
        success_event,
        as_of
    )

    primary_count = None

    if (
        primary_report is not None
        and is_settled(primary_report, as_of)
        and primary_report.get("count") is not None
        and primary_report["count"] >= 0
    ):
        primary_count = primary_report["count"]

    cost_per_outcome = safe_divide(
        delivery["spend_usd"],
        primary_count
    )

    # Secondary metrics
    secondary_metrics = {}

    metric_names = {
        report["metric"]
        for report in item["secondary"]
    }

    for metric_name in metric_names:

        matching = [
            report for report in item["secondary"]
            if report["metric"] == metric_name
        ]

        windows = {
            report["window_days"]
            for report in matching
        }

        secondary_metrics[metric_name] = []

        for window in windows:

            window_reports = [
                report for report in matching
                if report["window_days"] == window
                and report.get("reported_on") is not None
                and report["reported_on"] <= as_of
            ]

            if not window_reports:
                continue

            # Select the latest report first, then validate it.
            report = max(
                window_reports,
                key=lambda item: item["reported_on"]
            )

            if not is_settled(report, as_of):
                continue

            numerator = report.get("numerator")
            denominator = report.get("denominator")

            if (
                numerator is None
                or denominator is None
                or denominator <= 0
                or numerator < 0
            ):
                continue

            rate = safe_divide(numerator, denominator)

            secondary_metrics[metric_name].append({
                "window_days": window,
                "numerator": numerator,
                "denominator": denominator,
                "value_pct": rate * 100,
                "status": "available"
            })

    return {
        "delivery_id": delivery["delivery_id"],
        "ad_id": item["ad"]["ad_id"],
        "scope_id": item["scope"]["scope_id"],
        "region": item["scope"]["region"],
        "eligible": bool(item["scope"]["eligible"]),
        "spend_usd": delivery["spend_usd"],
        "impressions": delivery["impressions"],
        "clicks": delivery["clicks"],
        "ctr_pct": ctr,
        "success_event": success_event,
        "primary_outcome_count": primary_count,
        "primary_outcome_definition": (
            primary_report.get("measurement_definition")
            if primary_report else None
        ),
        "cost_per_outcome": cost_per_outcome,
        "secondary_metrics": secondary_metrics
    }


def aggregate_metrics(delivery_metrics):

    groups = defaultdict(lambda: {
        "spend_usd": 0,
        "impressions": 0,
        "clicks": 0,
        "delivery_count": 0,
        "known_primary_counts": [],
        "missing_primary_deliveries": 0,
        "secondary": defaultdict(lambda: {
            "numerator": 0,
            "denominator": 0,
            "delivery_count": 0
        })
    })

    for item in delivery_metrics:

        key = (item["ad_id"], item["scope_id"])
        group = groups[key]

        group["spend_usd"] += item["spend_usd"]
        group["impressions"] += item["impressions"]
        group["clicks"] += item["clicks"]
        group["delivery_count"] += 1

        if item["primary_outcome_count"] is None:
            group["missing_primary_deliveries"] += 1
        else:
            group["known_primary_counts"].append(
                item["primary_outcome_count"]
            )

        for metric_name, reports in item["secondary_metrics"].items():

            for report in reports:

                if report["status"] != "available":
                    continue

                secondary_key = (
                    metric_name,
                    report["window_days"]
                )

                secondary = group["secondary"][secondary_key]

                secondary["numerator"] += report["numerator"]
                secondary["denominator"] += report["denominator"]
                secondary["delivery_count"] += 1

    results = {}

    for (ad_id, scope_id), group in groups.items():

        impressions = group["impressions"]
        clicks = group["clicks"]

        # Do not add outcomes across deliveries without proof
        # that their measurement cohorts are disjoint.
        if group["delivery_count"] == 1:
            outcomes = (
                group["known_primary_counts"][0]
                if len(group["known_primary_counts"]) == 1
                else None
            )
            aggregation_status = "single_delivery"
        else:
            outcomes = None
            aggregation_status = "unknown_cohort_overlap"

        secondary_results = {}

        for (metric_name, window), data in group["secondary"].items():

            rate = safe_divide(
                data["numerator"],
                data["denominator"]
            )

            secondary_results[f"{metric_name}_{window}d"] = {
                "numerator": data["numerator"],
                "denominator": data["denominator"],
                "value_pct": rate * 100 if rate is not None else None,
                "deliveries_with_evidence": data["delivery_count"]
            }

        results[(ad_id, scope_id)] = {
            "ad_id": ad_id,
            "scope_id": scope_id,
            "spend_usd": group["spend_usd"],
            "impressions": impressions,
            "clicks": clicks,
            "delivery_count": group["delivery_count"],
            "primary_outcomes": outcomes,
            "primary_outcome_aggregation_status": aggregation_status,
            "missing_primary_deliveries": group["missing_primary_deliveries"],
            "ctr_pct": (
                clicks / impressions * 100
                if impressions > 0 else None
            ),
            "cost_per_outcome": safe_divide(
                group["spend_usd"],
                outcomes
            ),
            "secondary_metrics": secondary_results
        }

    return results
