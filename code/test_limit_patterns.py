
from database import Database

db = Database()

records = db.fetch_all(
    "ad_limits",
    """
    SELECT *
    FROM ad_limits
    ORDER BY limit_id
    LIMIT 20
    """
)

print("\nAD LIMIT DATASET SAMPLE")
print("=" * 70)

for record in records:
    print(
        "Limit:", record["limit_id"],
        "| Scope:", record["scope_id"],
        "| Ad:", record["ad_id"],
        "| Max spend:", record["max_spend_usd"],
        "| Remaining capacity:", record["remaining_capacity"],
        "| Reason:", record["reason"]
    )

db.close()
