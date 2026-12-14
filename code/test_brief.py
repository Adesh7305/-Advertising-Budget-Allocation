
from pathlib import Path

dataset_dir = Path(__file__).resolve().parent.parent / "dataset"
brief_dir = dataset_dir / "campaign_briefs"

for path in brief_dir.glob("*.md"):

    content = path.read_text(encoding="utf-8")

    if "campaign_03" in content.lower() or "starbucks" in content.lower():

        print("\nFILE:", path.name)
        print("=" * 70)
        print(content)
