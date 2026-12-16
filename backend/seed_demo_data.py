"""Seed unverified sample data so the app can be tried without an API key.

Usage:  python scripts_seed.py
"""
from datetime import date

from app.models import RecordIn
from app.services.records import upsert_records

today = date.today()
S = "Demo sample data"
prices = [
    ("Tomato", "Davangere", 1200, 2400, 1800),
    ("Onion", "Davangere", 1500, 2600, 2100),
    ("Arecanut", "Shivamogga", 45000, 52000, 49000),
    ("Maize", "Davangere", 2100, 2350, 2250),
    ("Ragi", "Hassan", 3200, 3900, 3600),
    ("Groundnut", "Chitradurga", 5800, 6600, 6200),
    ("Tomato", "Bengaluru", 1500, 2800, 2200),
]
recs = [
    RecordIn(record_type="price", commodity=c, market=m, min_price=lo, max_price=hi, modal_price=mo,
             record_date=today, source_name=S, verified=False)
    for c, m, lo, hi, mo in prices
]
recs += [
    RecordIn(record_type="arrival", commodity="Tomato", market="Davangere", arrival_qty=840,
             record_date=today, source_name=S, verified=False),
    RecordIn(record_type="auction", market="Davangere", auction_time="6:00 AM - 1:00 PM",
             record_date=today, source_name=S, verified=False),
    RecordIn(record_type="notice", title="Minimum support price notice for Ragi",
             body="Government has announced procurement of Ragi at the minimum support price; farmers should register at the nearest Raitha Samparka Kendra.",
             record_date=today, source_name=S, verified=False),
]
print("stored", upsert_records(recs), "demo records")
