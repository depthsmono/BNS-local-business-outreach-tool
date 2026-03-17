#!/usr/bin/env python3
"""
Step 1: Pull local business listings from Yelp Fusion API.

Searches for community-facing businesses (restaurants, cafes, shops, salons, etc.)
in the target zip codes and saves them to a staging CSV for email enrichment.

Usage:
    export YELP_API_KEY="your_key_here"
    python pull_yelp.py

Get a free API key at: https://www.yelp.com/developers/v3/manage_app
"""

import csv
import json
import os
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("Run: pip install requests")

API_KEY = os.environ.get("YELP_API_KEY", "")
SEARCH_URL = "https://api.yelp.com/v3/businesses/search"
DETAIL_URL = "https://api.yelp.com/v3/businesses/"

TARGET_ZIPS = ["11231", "11215", "11201"]

CATEGORIES = [
    "restaurants",
    "cafes",
    "bakeries",
    "bars",
    "wine_bars",
    "breweries",
    "juicebars",
    "icecream",
    "delis",
    "pizza",
    "bookstores",
    "toystores",
    "childcloth",
    "baby_gear",
    "florists",
    "giftshopping",
    "stationery",
    "jewelry",
    "womenscloth",
    "menscloth",
    "shoe_stores",
    "sportswear",
    "vintage",
    "antiques",
    "furniture",
    "homedecor",
    "hardware",
    "bikes",
    "gyms",
    "yoga",
    "pilates",
    "martialarts",
    "dance_schools",
    "hair",
    "barbers",
    "nail_salons",
    "skincare",
    "spas",
    "massage",
    "dentists",
    "physicians",
    "chiropractors",
    "optometrists",
    "veterinarians",
    "petstore",
    "grooming",
    "dryclean",
    "tailors",
    "framing",
    "printingservices",
    "artgalleries",
    "musicinstrumentservices",
    "tutoring",
    "childcare",
    "photographers",
]

STAGING_PATH = Path(__file__).parent / "yelp_businesses.csv"
STAGING_FIELDS = [
    "yelp_id", "name", "phone", "url", "website",
    "address", "city", "zip_code", "categories",
]


def search_businesses(zip_code, category, offset=0):
    resp = requests.get(
        SEARCH_URL,
        headers={"Authorization": f"Bearer {API_KEY}"},
        params={
            "location": zip_code,
            "categories": category,
            "limit": 50,
            "offset": offset,
            "sort_by": "distance",
        },
        timeout=15,
    )
    if resp.status_code == 429:
        print("  Rate limited — waiting 5s...")
        time.sleep(5)
        return search_businesses(zip_code, category, offset)
    resp.raise_for_status()
    return resp.json().get("businesses", [])


def normalize(biz):
    loc = biz.get("location", {})
    return {
        "yelp_id": biz["id"],
        "name": biz.get("name", ""),
        "phone": biz.get("display_phone", ""),
        "url": biz.get("url", ""),
        "website": "",
        "address": " ".join(loc.get("display_address", [])),
        "city": loc.get("city", ""),
        "zip_code": loc.get("zip_code", ""),
        "categories": ", ".join(c["title"] for c in biz.get("categories", [])),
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


def main():
    if not API_KEY:
        print("Set YELP_API_KEY environment variable first.")
        print("Get a free key at: https://www.yelp.com/developers/v3/manage_app")
        sys.exit(1)

    existing = load_existing()
    print(f"Loaded {len(existing)} existing businesses from staging file.")

    new_count = 0
    for zip_code in TARGET_ZIPS:
        for cat in CATEGORIES:
            print(f"  Searching {cat} in {zip_code}...", end="", flush=True)
            try:
                results = search_businesses(zip_code, cat)
            except Exception as e:
                print(f" error: {e}")
                continue

            added = 0
            for biz in results:
                loc = biz.get("location", {})
                biz_zip = loc.get("zip_code", "")
                if biz_zip not in TARGET_ZIPS:
                    continue
                record = normalize(biz)
                if record["yelp_id"] not in existing:
                    existing[record["yelp_id"]] = record
                    added += 1
                    new_count += 1

            print(f" {len(results)} results, {added} new")
            time.sleep(0.3)

    save_all(existing)
    print(f"\nDone. {new_count} new businesses added. Total: {len(existing)}")
    print(f"Saved to {STAGING_PATH}")


if __name__ == "__main__":
    main()
