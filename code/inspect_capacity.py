
from database import Database

db = Database()

records = db.fetch_all(
    "ad_limits",
    """
    SELECT *
    FROM ad_limits
    WHERE remaining_capacity IS NOT NULL
    ORDER BY scope_id, ad_id, effective_on, reported_on
    """
)

for record in records:
    print(record)

db.close()
