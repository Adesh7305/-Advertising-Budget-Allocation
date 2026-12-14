
from database import Database

db = Database()

print("\nSECONDARY REPORT PATTERNS")
print("=" * 65)

rows = db.fetch_all(
    "secondary_reports",
    """
    SELECT
        metric,
        window_days,
        COUNT(*) AS report_count,
        COUNT(DISTINCT delivery_id) AS delivery_count,
        COUNT(DISTINCT reported_on) AS reporting_dates
    FROM secondary_reports
    GROUP BY metric, window_days
    ORDER BY metric, window_days
    """
)

for row in rows:
    print(row)

print("\nREPEATED SECONDARY REPORTS")
print("=" * 65)

rows = db.fetch_all(
    "secondary_reports",
    """
    SELECT
        delivery_id,
        metric,
        window_days,
        COUNT(*) AS report_count
    FROM secondary_reports
    GROUP BY delivery_id, metric, window_days
    HAVING COUNT(*) > 1
    ORDER BY report_count DESC
    LIMIT 20
    """
)

for row in rows:
    print(row)

db.close()
