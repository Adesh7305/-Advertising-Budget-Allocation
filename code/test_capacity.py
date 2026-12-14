
from database import Database

db = Database()

records = db.fetch_all(
    "ad_limits",
    """
    SELECT *
    FROM ad_limits
    WHERE remaining_capacity IS NOT NULL
    ORDER BY limit_id
    """
)

print("\nRECORDS WITH REMAINING CAPACITY")
print("=" * 75)
print("Total records:", len(records))

for record in records:
    print(
        "\nLimit:", record["limit_id"],
        "| Scope:", record["scope_id"],
        "| Ad:", record["ad_id"]
    )
    print("Max spend:", record["max_spend_usd"])
    print("Remaining capacity:", record["remaining_capacity"])
    print("Reason:", record["reason"])

db.close()
