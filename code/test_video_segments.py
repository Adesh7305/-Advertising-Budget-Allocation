
from database import Database

db = Database()

delivery_ids = ["delivery_03", "delivery_04"]

for delivery_id in delivery_ids:

    records = db.fetch_all(
        "video_segment_metrics",
        """
        SELECT *
        FROM video_segment_metrics
        WHERE delivery_id = ?
        ORDER BY segment_start_ms
        """,
        (delivery_id,)
    )

    print("\nDELIVERY:", delivery_id)
    print("=" * 65)

    if not records:
        print("No video segment metrics found.")
        continue

    for record in records:
        print(
            "Timestamp:",
            record["segment_start_ms"],
            "-",
            record["segment_end_ms"],
            "ms"
        )
        print("Playbacks at start:", record["playbacks_at_start"])
        print("Playbacks at end:", record["playbacks_at_end"])
        print("CTA clicks:", record["cta_clicks"])
        print("Reported:", record["reported_on"])
        print("-" * 40)

db.close()
