
from database import Database

db = Database()

print("STAGE DISTRIBUTION")
rows = db.fetch_all(
    "outcome_reports",
    """
    SELECT stage, COUNT(*) AS records,
           COUNT(DISTINCT delivery_id) AS deliveries
    FROM outcome_reports
    GROUP BY stage
    ORDER BY records DESC
    """
)
for row in rows:
    print(row)

print("\nREPEATED DELIVERY/EVENT/STAGE GROUPS")
groups = db.fetch_all(
    "outcome_reports",
    """
    SELECT delivery_id, event, stage, COUNT(*) AS reports
    FROM outcome_reports
    GROUP BY delivery_id, event, stage
    HAVING COUNT(*) > 1
    ORDER BY reports DESC
    LIMIT 3
    """
)

for group in groups:
    print("\nGROUP:", group)

    history = db.fetch_all(
        "outcome_reports",
        """
        SELECT count, reported_on, settles_on,
               measurement_definition
        FROM outcome_reports
        WHERE delivery_id = ?
          AND event = ?
          AND stage = ?
        ORDER BY reported_on
        """,
        (group["delivery_id"], group["event"], group["stage"])
    )

    for report in history:
        print(report)

print("\nDISTINCT MEASUREMENT DEFINITIONS")
definitions = db.fetch_all(
    "outcome_reports",
    """
    SELECT measurement_definition, COUNT(*) AS records
    FROM outcome_reports
    GROUP BY measurement_definition
    ORDER BY records DESC
    LIMIT 5
    """
)
for item in definitions:
    print(item)

db.close()
