
from database import Database

db = Database()

records = db.fetch_all(
    "ad_limits",
    """
    SELECT
        scope_id,
        ad_id,
        COUNT(*) AS record_count
    FROM ad_limits
    GROUP BY scope_id, ad_id
    HAVING COUNT(*) > 1
    ORDER BY record_count DESC
    """
)

print("Pairs with multiple limit records:", len(records))

for item in records:
    print("\nPAIR:", item["scope_id"], item["ad_id"])

    history = db.fetch_all(
        "ad_limits",
        """
        SELECT *
        FROM ad_limits
        WHERE scope_id = ? AND ad_id = ?
        ORDER BY reported_on, effective_on
        """,
        (item["scope_id"], item["ad_id"])
    )

    for record in history:
        print(record)

db.close()
