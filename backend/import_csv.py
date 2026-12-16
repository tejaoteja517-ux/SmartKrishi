"""Import a mandi price CSV from the command line.

Usage:  python import_csv.py prices.csv [--dry-run] [--source "Agmarknet"] [--all-states]
"""
import argparse
import json
from datetime import timedelta

from app.services.csv_import import parse_csv
from app.services.records import upsert_records

ap = argparse.ArgumentParser()
ap.add_argument("path")
ap.add_argument("--source", default="CSV import")
ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--all-states", action="store_true")
a = ap.parse_args()

records, report = parse_csv(open(a.path, "rb").read(), a.source, True, None if a.all_states else "Karnataka")
if records and not a.dry_run:
    newest = max(r.record_date for r in records)
    report["stored"] = upsert_records(records, newest - timedelta(days=14))
print(json.dumps(report, indent=2, ensure_ascii=False))
