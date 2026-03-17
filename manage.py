#!/usr/bin/env python3
"""
BNS Community Spring Fling — Contact Database Manager

Usage:
    python manage.py add
    python manage.py list [--zip ZIP] [--role ROLE]
    python manage.py search TERM
    python manage.py stats
    python manage.py export [--zip ZIP] [--format FORMAT]
"""

import argparse
import csv
import os
import sys
from pathlib import Path

DB_PATH = Path(__file__).parent / "contacts.csv"
TARGET_ZIPS = {"11231", "11215", "11201"}
VALID_ROLES = {"owner", "cofounder", "partner", "principal"}
FIELDS = ["first_name", "last_name", "email", "business_name", "role", "zip_code", "source", "notes"]


def load_contacts():
    if not DB_PATH.exists():
        return []
    with open(DB_PATH, newline="") as f:
        return list(csv.DictReader(f))


def save_contacts(contacts):
    with open(DB_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(contacts)


def add_contact():
    print("— Add a new contact —")
    first = input("First name: ").strip()
    if not first:
        print("First name is required.")
        return

    last = input("Last name (optional): ").strip()

    email = input("Email: ").strip()
    if not email or "@" not in email:
        print("A valid email is required.")
        return

    business = input("Business name: ").strip()

    role = input(f"Role ({', '.join(sorted(VALID_ROLES))}): ").strip().lower()
    if role not in VALID_ROLES:
        print(f"Role must be one of: {', '.join(sorted(VALID_ROLES))}")
        return

    zip_code = input(f"Zip code ({', '.join(sorted(TARGET_ZIPS))}): ").strip()
    if zip_code not in TARGET_ZIPS:
        confirm = input(f"  '{zip_code}' is outside target zips. Add anyway? (y/n): ").strip().lower()
        if confirm != "y":
            return

    source = input("Source (e.g. google-maps, yelp, website, referral): ").strip()
    notes = input("Notes (optional): ").strip()

    contacts = load_contacts()

    if any(c["email"].lower() == email.lower() for c in contacts):
        print(f"  Duplicate: {email} already exists. Skipping.")
        return

    contacts.append({
        "first_name": first,
        "last_name": last,
        "email": email,
        "business_name": business,
        "role": role,
        "zip_code": zip_code,
        "source": source,
        "notes": notes,
    })
    save_contacts(contacts)
    print(f"  Added {first} ({email}).")


def list_contacts(zip_filter=None, role_filter=None):
    contacts = load_contacts()
    if zip_filter:
        contacts = [c for c in contacts if c["zip_code"] == zip_filter]
    if role_filter:
        contacts = [c for c in contacts if c["role"].lower() == role_filter.lower()]

    if not contacts:
        print("No contacts found.")
        return

    try:
        from tabulate import tabulate
        rows = [[c["first_name"], c["last_name"], c["email"], c["business_name"], c["role"], c["zip_code"]] for c in contacts]
        print(tabulate(rows, headers=["First", "Last", "Email", "Business", "Role", "Zip"], tablefmt="simple"))
    except ImportError:
        for c in contacts:
            print(f"  {c['first_name']} {c['last_name']} | {c['email']} | {c['business_name']} | {c['role']} | {c['zip_code']}")

    print(f"\n{len(contacts)} contact(s)")


def search_contacts(term):
    contacts = load_contacts()
    term_lower = term.lower()
    matches = [
        c for c in contacts
        if any(term_lower in v.lower() for v in c.values())
    ]

    if not matches:
        print(f"No contacts matching '{term}'.")
        return

    try:
        from tabulate import tabulate
        rows = [[c["first_name"], c["last_name"], c["email"], c["business_name"], c["role"], c["zip_code"]] for c in matches]
        print(tabulate(rows, headers=["First", "Last", "Email", "Business", "Role", "Zip"], tablefmt="simple"))
    except ImportError:
        for c in matches:
            print(f"  {c['first_name']} {c['last_name']} | {c['email']} | {c['business_name']} | {c['role']} | {c['zip_code']}")

    print(f"\n{len(matches)} match(es)")


def show_stats():
    contacts = load_contacts()
    if not contacts:
        print("Database is empty.")
        return

    print(f"Total contacts: {len(contacts)}")
    print()

    zip_counts = {}
    for c in contacts:
        z = c["zip_code"]
        zip_counts[z] = zip_counts.get(z, 0) + 1
    print("By zip code:")
    for z in sorted(zip_counts):
        print(f"  {z}: {zip_counts[z]}")

    print()
    role_counts = {}
    for c in contacts:
        r = c["role"]
        role_counts[r] = role_counts.get(r, 0) + 1
    print("By role:")
    for r in sorted(role_counts):
        print(f"  {r}: {role_counts[r]}")


def export_contacts(zip_filter=None, fmt="csv"):
    contacts = load_contacts()
    if zip_filter:
        contacts = [c for c in contacts if c["zip_code"] == zip_filter]

    if not contacts:
        print("No contacts to export.")
        return

    if fmt == "emails":
        for c in contacts:
            name = c["first_name"]
            if c["last_name"]:
                name += " " + c["last_name"]
            print(f"{name} <{c['email']}>")
    elif fmt == "csv":
        suffix = f"_{zip_filter}" if zip_filter else ""
        out_path = DB_PATH.parent / f"export{suffix}.csv"
        with open(out_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(contacts)
        print(f"Exported {len(contacts)} contact(s) to {out_path.name}")
    else:
        print(f"Unknown format: {fmt}. Use 'csv' or 'emails'.")


def main():
    parser = argparse.ArgumentParser(description="BNS Community Spring Fling contact manager")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("add", help="Add a new contact interactively")

    ls = sub.add_parser("list", help="List contacts")
    ls.add_argument("--zip", help="Filter by zip code")
    ls.add_argument("--role", help="Filter by role")

    sr = sub.add_parser("search", help="Search contacts")
    sr.add_argument("term", help="Search term")

    sub.add_parser("stats", help="Show database statistics")

    ex = sub.add_parser("export", help="Export contacts")
    ex.add_argument("--zip", help="Filter by zip code")
    ex.add_argument("--format", default="csv", choices=["csv", "emails"], help="Export format (default: csv)")

    args = parser.parse_args()

    if args.command == "add":
        add_contact()
    elif args.command == "list":
        list_contacts(zip_filter=args.zip, role_filter=args.role)
    elif args.command == "search":
        search_contacts(args.term)
    elif args.command == "stats":
        show_stats()
    elif args.command == "export":
        export_contacts(zip_filter=args.zip, fmt=args.format)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
