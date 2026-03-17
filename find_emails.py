#!/usr/bin/env python3
"""
Step 2: Find email addresses for businesses by scraping their websites.

Reads the Yelp staging CSV, visits each business's website (via Yelp page
scraping or direct URL), and looks for email addresses and owner/contact names.

Usage:
    python find_emails.py                  # scrape websites for emails
    python find_emails.py --hunter         # also use Hunter.io API
    python find_emails.py --limit 50       # only process first 50 businesses

Set HUNTER_API_KEY env var to enable Hunter.io email lookup.
"""

import argparse
import csv
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    sys.exit("Run: pip install requests beautifulsoup4")

STAGING_PATH = Path(__file__).parent / "yelp_businesses.csv"
ENRICHED_PATH = Path(__file__).parent / "enriched_businesses.csv"
CONTACTS_PATH = Path(__file__).parent / "contacts.csv"

ENRICHED_FIELDS = [
    "yelp_id", "name", "phone", "url", "website",
    "address", "city", "zip_code", "categories",
    "emails_found", "owner_name_guess",
]

CONTACT_FIELDS = [
    "first_name", "last_name", "email", "business_name",
    "role", "zip_code", "source", "notes",
]

EMAIL_RE = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
)

SKIP_EMAIL_PATTERNS = [
    "example.com", "sentry.io", "wixpress.com", "squarespace.com",
    "googleapis.com", "w3.org", "schema.org", "wordpress.com",
    "gravatar.com", "cloudflare", ".png", ".jpg", ".gif",
    "noreply", "no-reply", "mailer-daemon", "postmaster",
    "webpack", "localhost", "test@", "email@",
]

OWNER_KEYWORDS = re.compile(
    r"(owner|founder|co-?founder|partner|principal|proprietor|chef.owner|"
    r"created by|started by|established by|opened by)",
    re.IGNORECASE,
)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
})


def load_staging():
    if not STAGING_PATH.exists():
        sys.exit(f"Run pull_yelp.py first — {STAGING_PATH} not found.")
    with open(STAGING_PATH, newline="") as f:
        return list(csv.DictReader(f))


def load_enriched():
    if not ENRICHED_PATH.exists():
        return {}
    with open(ENRICHED_PATH, newline="") as f:
        return {row["yelp_id"]: row for row in csv.DictReader(f)}


def save_enriched(records):
    with open(ENRICHED_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=ENRICHED_FIELDS)
        writer.writeheader()
        for r in sorted(records.values(), key=lambda x: (x["zip_code"], x["name"])):
            writer.writerow(r)


def is_junk_email(email):
    email_lower = email.lower()
    return any(pat in email_lower for pat in SKIP_EMAIL_PATTERNS)


def scrape_website_for_email(url):
    """Visit a URL and extract email addresses from the page."""
    emails = set()
    owner_guess = ""
    try:
        resp = SESSION.get(url, timeout=10, allow_redirects=True)
        if resp.status_code != 200:
            return emails, owner_guess
        soup = BeautifulSoup(resp.text, "html.parser")

        for match in EMAIL_RE.finditer(resp.text):
            candidate = match.group(0).strip(".,;:!?)")
            if not is_junk_email(candidate):
                emails.add(candidate.lower())

        for link in soup.find_all("a", href=True):
            href = link["href"]
            if href.startswith("mailto:"):
                addr = href[7:].split("?")[0].strip()
                if addr and not is_junk_email(addr):
                    emails.add(addr.lower())

    except Exception:
        pass

    return emails, owner_guess


def scrape_yelp_for_website(yelp_url):
    """Get the actual business website from the Yelp business page."""
    try:
        resp = SESSION.get(yelp_url, timeout=10)
        if resp.status_code != 200:
            return ""
        soup = BeautifulSoup(resp.text, "html.parser")
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if "/biz_redir" in href and "url=" in href:
                from urllib.parse import parse_qs, urlparse as up
                params = parse_qs(up(href).query)
                if "url" in params:
                    return params["url"][0]
        for link in soup.find_all("a", href=True):
            text = link.get_text(strip=True).lower()
            if "business website" in text or "business site" in text:
                return link["href"]
    except Exception:
        pass
    return ""


def try_contact_and_about_pages(base_url):
    """Try common contact/about page paths to find more emails."""
    emails = set()
    parsed = urlparse(base_url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    for path in ["/contact", "/about", "/contact-us", "/about-us", "/our-story", "/team"]:
        try:
            page_emails, _ = scrape_website_for_email(base + path)
            emails.update(page_emails)
        except Exception:
            pass
        time.sleep(0.3)
    return emails


def hunter_domain_search(domain, api_key):
    """Use Hunter.io to find emails for a domain."""
    emails = []
    try:
        resp = requests.get(
            "https://api.hunter.io/v2/domain-search",
            params={"domain": domain, "api_key": api_key},
            timeout=10,
        )
        data = resp.json()
        for email_obj in data.get("data", {}).get("emails", []):
            addr = email_obj.get("value", "")
            if addr:
                emails.append({
                    "email": addr,
                    "first_name": email_obj.get("first_name", ""),
                    "last_name": email_obj.get("last_name", ""),
                    "position": email_obj.get("position", ""),
                    "confidence": email_obj.get("confidence", 0),
                })
    except Exception:
        pass
    return emails


def process_business(biz, use_hunter=False, hunter_key=""):
    """Process a single business: find website, scrape for emails."""
    record = {field: biz.get(field, "") for field in ENRICHED_FIELDS}

    website = biz.get("website", "").strip()

    if not website and biz.get("url"):
        print(f"    Checking Yelp page for website link...", end="", flush=True)
        website = scrape_yelp_for_website(biz["url"])
        if website:
            print(f" found: {website}")
        else:
            print(" none found")
        time.sleep(0.5)

    record["website"] = website
    all_emails = set()

    if website:
        print(f"    Scraping {website}...", end="", flush=True)
        emails, owner = scrape_website_for_email(website)
        all_emails.update(emails)
        print(f" {len(emails)} email(s)")

        if owner:
            record["owner_name_guess"] = owner

        print(f"    Trying contact/about pages...", end="", flush=True)
        extra = try_contact_and_about_pages(website)
        all_emails.update(extra)
        print(f" {len(extra)} more email(s)")

        if use_hunter and hunter_key:
            domain = urlparse(website).netloc
            if domain:
                print(f"    Hunter.io lookup for {domain}...", end="", flush=True)
                hunter_results = hunter_domain_search(domain, hunter_key)
                for hr in hunter_results:
                    all_emails.add(hr["email"])
                    if hr.get("first_name") and not record["owner_name_guess"]:
                        record["owner_name_guess"] = f"{hr['first_name']} {hr['last_name']}"
                print(f" {len(hunter_results)} result(s)")

    record["emails_found"] = "; ".join(sorted(all_emails))
    return record


def export_to_contacts(enriched_records):
    """Export enriched records to the final contacts.csv."""
    existing_emails = set()
    if CONTACTS_PATH.exists():
        with open(CONTACTS_PATH, newline="") as f:
            for row in csv.DictReader(f):
                existing_emails.add(row["email"].lower())

    new_contacts = []
    for rec in enriched_records.values():
        if not rec.get("emails_found"):
            continue
        for email in rec["emails_found"].split("; "):
            email = email.strip()
            if not email or email.lower() in existing_emails:
                continue

            name_parts = rec.get("owner_name_guess", "").split(None, 1)
            first = name_parts[0] if name_parts else ""
            last = name_parts[1] if len(name_parts) > 1 else ""

            new_contacts.append({
                "first_name": first,
                "last_name": last,
                "email": email,
                "business_name": rec["name"],
                "role": "owner",
                "zip_code": rec["zip_code"],
                "source": "yelp+website",
                "notes": rec.get("categories", ""),
            })
            existing_emails.add(email.lower())

    if new_contacts:
        file_exists = CONTACTS_PATH.exists() and CONTACTS_PATH.stat().st_size > 0
        with open(CONTACTS_PATH, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CONTACT_FIELDS)
            if not file_exists:
                writer.writeheader()
            writer.writerows(new_contacts)

    return len(new_contacts)


def main():
    parser = argparse.ArgumentParser(description="Find emails for Yelp businesses")
    parser.add_argument("--hunter", action="store_true", help="Also use Hunter.io API")
    parser.add_argument("--limit", type=int, default=0, help="Only process N businesses")
    parser.add_argument("--export", action="store_true", help="Export results to contacts.csv")
    args = parser.parse_args()

    hunter_key = os.environ.get("HUNTER_API_KEY", "") if args.hunter else ""

    staging = load_staging()
    enriched = load_enriched()
    print(f"Loaded {len(staging)} businesses from Yelp staging.")
    print(f"Already enriched: {len(enriched)}")

    to_process = [b for b in staging if b["yelp_id"] not in enriched]
    if args.limit:
        to_process = to_process[:args.limit]

    print(f"Processing {len(to_process)} businesses...\n")

    for i, biz in enumerate(to_process):
        print(f"[{i+1}/{len(to_process)}] {biz['name']} ({biz['zip_code']})")
        result = process_business(biz, use_hunter=args.hunter, hunter_key=hunter_key)
        enriched[result["yelp_id"]] = result
        save_enriched(enriched)
        time.sleep(0.5)

    with_emails = sum(1 for r in enriched.values() if r.get("emails_found"))
    print(f"\nEnrichment complete. {with_emails}/{len(enriched)} businesses have emails.")
    print(f"Saved to {ENRICHED_PATH}")

    if args.export or input("\nExport to contacts.csv now? (y/n): ").strip().lower() == "y":
        count = export_to_contacts(enriched)
        print(f"Added {count} new contacts to {CONTACTS_PATH}")


if __name__ == "__main__":
    main()
