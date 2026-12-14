
from database import Database

db = Database()

delivery_ids = [
    "delivery_01",
    "delivery_02",
    "delivery_03",
    "delivery_04"
]

print("\nA/B TEST EVIDENCE")
print("=" * 65)

for delivery_id in delivery_ids:

    records = db.fetch_all(
        "ab_tests",
        """
        SELECT *
        FROM ab_tests
        WHERE delivery_id = ?
        ORDER BY reported_on
        """,
        (delivery_id,)
    )

    print("\nDelivery:", delivery_id)

    if not records:
        print("No A/B test record found.")
        continue

    for record in records:
        print("Comparison:", record["comparison_id"])
        print("Arm:", record["arm_id"])
        print("Assignment:", record["assignment_method"])
        print("Changed:", record["changed_element"])
        print("Held fixed:", record["held_fixed"])
        print("Reported:", record["reported_on"])

db.close()
