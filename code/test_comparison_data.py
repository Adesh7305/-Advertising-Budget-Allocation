
from evidence import EvidenceRetriever
from comparison import analyze_comparisons
from request import load_requests


def main():
    requests = load_requests()

    if not requests:
        raise ValueError("No marketing requests found.")

    request = next(
        item for item in requests
        if item["case_id"] == "case_41"
    )

    retriever = EvidenceRetriever()

    evidence = retriever.retrieve(
        request["case_id"],
        request["campaign_id"],
        request["as_of"],
    )

    results = analyze_comparisons(evidence, request)

    print("\nA/B COMPARISON ANALYSIS")
    print("=" * 70)
    print("Case:", request["case_id"])
    print("Campaign:", request["campaign_id"])
    print("As of:", request["as_of"])
    print("Comparisons found:", len(results))

    for result in results:
        print("\nComparison:", result["comparison_id"])
        print("Status:", result["status"])

        if result["status"] == "unusable":
            print("Reason:", result["reason"])
            continue

        print("Finding:", result["finding"])
        print("Observed winner:", result["observed_winner"])
        print("Metric:", result["comparison_metric"])
        print("Assignment:", result["assignment"])
        print("Treatment:", result["treatment"])
        print(
            "Causal conclusion supported:",
            result["causal_conclusion_supported"],
        )

        for arm_id, metrics in result["arms"].items():
            print("\nArm:", arm_id)
            print("Ads:", metrics["ad_ids"])
            print("Deliveries:", metrics["delivery_ids"])
            print("Spend:", metrics["spend_usd"])
            print("CTR:", metrics["ctr_pct"])
            print("Outcomes:", metrics["primary_outcomes"])


if __name__ == "__main__":
    main()
