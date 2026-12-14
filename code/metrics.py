
def safe_divide(numerator, denominator):
    """Return None when a valid calculation is not possible."""
    if numerator is None or denominator is None or denominator == 0:
        return None

    return numerator / denominator


def latest_available_report(reports, key):
    """
    Select the latest available report for each event/metric.
    Reports are snapshots, so we must not add repeated reports.
    """
    available = [
        report for report in reports
        if report["evidence_status"] == "available"
    ]

    if not available:
        return None

    return max(
        available,
        key=lambda report: report["reported_on"]
    )


def calculate_delivery_metrics(delivery, evidence, success_event):
    """
    Calculate performance metrics for one delivery.

    success_event comes from the marketing request.
    """

    # Basic delivery metrics
    ctr = safe_divide(
        delivery["clicks"],
        delivery["impressions"]
    )

    if ctr is not None:
        ctr *= 100

    # Find the requested primary outcome
    primary_reports = [
        report for report in evidence["outcomes"]
        if report["event"] == success_event
    ]

    primary_report = latest_available_report(
        primary_reports,
        "event"
    )

    primary_count = (
        primary_report["count"]
        if primary_report is not None
        else None
    )

    cost_per_primary_outcome = safe_divide(
        delivery["spend_usd"],
        primary_count
    )

    # Calculate secondary metrics
    secondary_metrics = {}

    metric_names = {
        report["metric"]
        for report in evidence["secondary"]
    }

    for metric_name in metric_names:
        matching_reports = [
            report for report in evidence["secondary"]
            if report["metric"] == metric_name
        ]

        report = latest_available_report(
            matching_reports,
            "metric"
        )

        if report is None:
            secondary_metrics[metric_name] = None
            continue

        rate = safe_divide(
            report["numerator"],
            report["denominator"]
        )

        secondary_metrics[metric_name] = (
            rate * 100 if rate is not None else None
        )

    return {
        "delivery_id": delivery["delivery_id"],
        "scope_id": delivery["scope_id"],
        "region": delivery["region"],
        "ad_id": delivery["ad_id"],
        "spend_usd": delivery["spend_usd"],
        "impressions": delivery["impressions"],
        "clicks": delivery["clicks"],
        "ctr_pct": ctr,
        "success_event": success_event,
        "primary_outcome_count": primary_count,
        "cost_per_primary_outcome": cost_per_primary_outcome,
        "secondary_metrics_pct": secondary_metrics
    }
