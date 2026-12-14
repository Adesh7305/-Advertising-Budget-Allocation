
def resolve_pair_limit(scope_id, ad_id, limits, as_of):
    """
    Resolve the latest applicable ad-specific limit.

    Future-effective and future-reported records are excluded.
    """
    applicable = [
        record
        for record in limits
        if record["scope_id"] == scope_id
        and record["ad_id"] == ad_id
        and record.get("effective_on")
        and record.get("reported_on")
        and record["effective_on"] <= as_of
        and record["reported_on"] <= as_of
    ]

    if not applicable:
        return {
            "status": "unverified",
            "max_spend_usd": None,
            "remaining_capacity": None,
            "reasons": [],
            "limit_ids": []
        }

    latest_effective = max(
        record["effective_on"] for record in applicable
    )

    latest_records = [
        record for record in applicable
        if record["effective_on"] == latest_effective
    ]

    latest_reported = max(
        record["reported_on"] for record in latest_records
    )

    current_records = [
        record for record in latest_records
        if record["reported_on"] == latest_reported
    ]

    spend_limits = [
        record["max_spend_usd"]
        for record in current_records
        if record.get("max_spend_usd") is not None
    ]

    capacities = [
        record["remaining_capacity"]
        for record in current_records
        if record.get("remaining_capacity") is not None
    ]

    max_spend = min(spend_limits) if spend_limits else None
    remaining_capacity = min(capacities) if capacities else None

    reasons = list(dict.fromkeys(
        record["reason"]
        for record in current_records
        if record.get("reason")
    ))

    blocked = (
        (max_spend is not None and max_spend <= 0)
        or (
            remaining_capacity is not None
            and remaining_capacity <= 0
        )
    )

    return {
        "status": "blocked" if blocked else "record_present",
        "max_spend_usd": max_spend,
        "remaining_capacity": remaining_capacity,
        "effective_on": latest_effective,
        "reported_on": latest_reported,
        "reasons": reasons,
        "limit_ids": [
            record["limit_id"] for record in current_records
        ]
    }


def resolve_constraints(evidence):
    as_of = evidence["as_of"]
    limits = evidence["limits"]

    constraints = {}

    for scope in evidence["scopes"]:
        scope_id = scope["scope_id"]
        eligible = bool(scope["eligible"])

        scope_cap = scope.get("max_spend_usd")

        for ad in evidence["ads"]:
            ad_id = ad["ad_id"]

            ad_limit = resolve_pair_limit(
                scope_id,
                ad_id,
                limits,
                as_of
            )

            ad_cap = ad_limit["max_spend_usd"]

            # Effective pair cap is the strictest available monetary cap.
            available_caps = [
                float(cap)
                for cap in (scope_cap, ad_cap)
                if cap is not None
            ]

            effective_cap = (
                min(available_caps)
                if available_caps else None
            )

            if not eligible:
                status = "ineligible"
            elif ad_limit["status"] == "blocked":
                status = "blocked"
            elif effective_cap is None or effective_cap <= 0:
                status = "unverified"
            else:
                status = "record_present"

            constraints[(ad_id, scope_id)] = {
                "ad_id": ad_id,
                "scope_id": scope_id,
                "eligible": eligible,
                "status": status,
                "max_spend_usd": effective_cap,
                "scope_max_spend_usd": scope_cap,
                "ad_max_spend_usd": ad_cap,
                "remaining_capacity": ad_limit["remaining_capacity"],
                "effective_on": ad_limit.get("effective_on"),
                "reported_on": ad_limit.get("reported_on"),
                "reasons": ad_limit["reasons"],
                "limit_ids": ad_limit["limit_ids"]
            }

    return constraints
