
import pandas as pd
from pathlib import Path

from evidence import EvidenceRetriever
from decision_metrics import (
    calculate_delivery_metrics,
    aggregate_metrics
)
from constraints import resolve_constraints
from allocation import allocate_budget


ROOT = Path(__file__).resolve().parent.parent
REQUESTS_PATH = ROOT / "dataset" / "sample_marketing_requests.csv"

requests = pd.read_csv(REQUESTS_PATH)

CASE_IDS = ["case_03", "case_12", "case_27"]

retriever = EvidenceRetriever()

try:
    for case_id in CASE_IDS:

        request_rows = requests.loc[
            requests["case_id"] == case_id
        ]

        if request_rows.empty:
            print(f"\nRequest not found: {case_id}")
            continue

        request = request_rows.iloc[0].to_dict()

        evidence = retriever.retrieve(
            request["case_id"],
            request["campaign_id"],
            request["as_of"]
        )

        delivery_metrics = [
            calculate_delivery_metrics(
                item,
                request["success_event"],
                request["as_of"]
            )
            for item in evidence["deliveries"]
        ]

        aggregated = aggregate_metrics(delivery_metrics)
        constraints = resolve_constraints(evidence)

        result = allocate_budget(
            request,
            aggregated,
            constraints
        )

        print("\n" + "=" * 70)
        print("CASE:", case_id)
        print("Campaign:", request["campaign_id"])
        print("Objective:", request["objective"])
        print("Budget:", request["budget_usd"])
        print("Outcome value:", request["outcome_value_usd"])
        print("Historical combinations:", len(aggregated))

        print("\nHISTORICAL METRICS:")

        for key, metrics in aggregated.items():
            constraint = constraints.get(key, {})

            print({
                "ad_id": key[0],
                "scope_id": key[1],
                "spend_usd": metrics["spend_usd"],
                "primary_outcomes": metrics["primary_outcomes"],
                "cost_per_outcome": metrics["cost_per_outcome"],
                "secondary_metrics": metrics["secondary_metrics"],
                "constraint_status": constraint.get("status"),
                "spend_cap": constraint.get("max_spend_usd")
            })

        print("\nALLOCATION RESULT:")
        print(result)

finally:
    retriever.close()
