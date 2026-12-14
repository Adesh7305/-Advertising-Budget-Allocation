
from database import Database

db = Database()

scope_ids = ["scope_29", "scope_110"]

for scope_id in scope_ids:

    print("\nSCOPE:", scope_id)
    print("=" * 60)

    records = db.fetch_all(
        "ad_limits",
        """
        SELECT *
        FROM ad_limits
        WHERE scope_id = ?
        ORDER BY effective_on, reported_on
        """,
        (scope_id,)
    )

    if not records:
        print("No limit records found.")
        continue

    for record in records:
        print(record)

db.close()
