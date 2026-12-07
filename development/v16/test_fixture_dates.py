"""Date of the checked-in catalogue snapshot, independent of wall-clock time."""
from datetime import date
from pathlib import Path
import json

def catalogue_date():
    root = Path(__file__).resolve().parent
    countries = json.loads((root / "country_profiles_draft_v16.json").read_text(encoding="utf-8"))
    packages = json.loads((root / "region_source_packages_v2.json").read_text(encoding="utf-8"))
    dates = []
    for p in countries["countries"].values():
        review = p["medicalReview"]
        if review.get("status") == "approved":
            dates.append(review["reviewedAt"])
            dates.extend(s["checkedAt"] for s in review["approvedSources"])
    dates.extend(p["checkedAt"] for p in packages["regions"] if p.get("checkedAt"))
    return date.fromisoformat(max(dates))
