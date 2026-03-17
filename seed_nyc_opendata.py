#!/usr/bin/env python3
"""
Seed the Yelp staging file with businesses from NYC Open Data.

Pulls DCA-licensed active businesses in the target zip codes and adds them
to yelp_businesses.csv (with yelp_id prefixed "nyc-" to avoid collisions).

Usage:
    python seed_nyc_opendata.py
"""

import csv
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("Run: pip install requests")

TARGET_ZIPS = ["11231", "11215", "11201"]
API_URL = "https://data.cityofnewyork.us/resource/w7w3-xahh.json"
STAGING_PATH = Path(__file__).parent / "yelp_businesses.csv"

STAGING_FIELDS = [
    "yelp_id", "name", "phone", "url", "website",
    "address", "city", "zip_code", "categories",
]

SKIP_CATEGORIES = {
    "Sightseeing Guide", "Tow Truck Driver", "General Vendor",
    "Locksmith", "Ticket Seller Individual",
}


def load_existing():
    if not STAGING_PATH.exists():
        return {}
    with open(STAGING_PATH, newline="") as f:
        return {row["yelp_id"]: row for row in csv.DictReader(f)}


def save_all(businesses):
    with open(STAGING_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=STAGING_FIELDS)
        writer.writeheader()
        for biz in sorted(businesses.values(), key=lambda b: (b["zip_code"], b["name"])):
            writer.writerow(biz)


def fetch_from_opendata():
    zip_list = ", ".join(f"'{z}'" for z in TARGET_ZIPS)
    params = {
        "$where": f"address_zip in ({zip_list}) AND license_status='Active'",
        "$limit": 500,
    }
    resp = requests.get(API_URL, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


def main():
    print("Fetching from NYC Open Data...")
    records = fetch_from_opendata()
    print(f"  Got {len(records)} active licensed businesses.")

    existing = load_existing()
    added = 0
    seen_names = set()

    for rec in records:
        cat = rec.get("business_category", "")
        if cat in SKIP_CATEGORIES:
            continue

        biz_name = rec.get("dba_trade_name") or rec.get("business_name", "")
        if not biz_name or biz_name in seen_names:
            continue
        seen_names.add(biz_name)

        building = rec.get("address_building", "")
        street = rec.get("address_street_name", "")
        address = f"{building} {street}".strip()
        phone = rec.get("contact_phone", "")
        zip_code = rec.get("address_zip", "")

        nyc_id = f"nyc-{rec.get('license_nbr', biz_name)}"
        if nyc_id in existing:
            continue

        existing[nyc_id] = {
            "yelp_id": nyc_id,
            "name": biz_name,
            "phone": phone,
            "url": "",
            "website": "",
            "address": f"{address}, Brooklyn, NY {zip_code}",
            "city": "Brooklyn",
            "zip_code": zip_code,
            "categories": cat,
        }
        added += 1

    save_all(existing)
    print(f"Added {added} businesses. Total in staging: {len(existing)}")
    print(f"Saved to {STAGING_PATH}")


if __name__ == "__main__":
    main()
