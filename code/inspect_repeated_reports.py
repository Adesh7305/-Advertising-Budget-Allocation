
from database import Database

db = Database()

delivery_id = "delivery_04"

rows = db.fetch_all(
    "secondary_reports",
    """
    SELECT *
    FROM secondary_reports
    WHERE delivery_id = ?
    ORDER BY reported_on
    """,
    (delivery_id,)
)

for row in rows:
    print(row)

db.close()
