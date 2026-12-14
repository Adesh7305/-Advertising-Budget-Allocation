
from evidence import EvidenceRetriever
from request import load_requests


def main():
    requests = load_requests()
    retriever = EvidenceRetriever()

    try:
        found = 0

        for request in requests:
            evidence = retriever.retrieve(
                request["case_id"],
                request["campaign_id"],
                request["as_of"],
            )

            comparison_ids = {
                item["comparison_id"]
                for delivery in evidence["deliveries"]
                for item in delivery.get("ab_tests", [])
            }

            if comparison_ids:
                print(
                    request["case_id"],
                    request["campaign_id"],
                    request["as_of"],
                    "Comparisons:",
                    len(comparison_ids),
                )
                found += 1

                if found == 10:
                    break

        print("\nRequests with A/B evidence found:", found)

    finally:
        retriever.db.close()


if __name__ == "__main__":
    main()

