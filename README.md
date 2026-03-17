# BNS Community Spring Fling — Outreach Machine

Builds a contact database of business owners in **11231** (Carroll Gardens, Cobble Hill, Red Hook), **11215** (Park Slope, Gowanus), and **11201** (Brooklyn Heights, Boerum Hill, Downtown Brooklyn) for soliciting school fundraiser donations.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Pipeline (3 steps)

### Step 1: Seed from NYC Open Data (no API key needed)

```bash
python seed_nyc_opendata.py
```

Pulls DCA-licensed businesses from the city's public dataset into `yelp_businesses.csv`.

### Step 2: Pull from Yelp (free API key)

Sign up at [yelp.com/developers](https://www.yelp.com/developers/v3/manage_app) and get a free API key, then:

```bash
export YELP_API_KEY="your_key_here"
python pull_yelp.py
```

This searches ~55 business categories across all 3 zip codes and saves results to `yelp_businesses.csv`. The Yelp free tier allows 5,000 API calls/day — this script uses ~165 calls (3 zips × 55 categories).

### Step 3: Find emails

```bash
python find_emails.py                # scrape business websites for emails
python find_emails.py --hunter       # also use Hunter.io (set HUNTER_API_KEY)
python find_emails.py --limit 50     # process 50 at a time
python find_emails.py --export       # auto-export to contacts.csv when done
```

This visits each business's website and scrapes for email addresses, checking the homepage plus common paths like `/contact`, `/about`, and `/team`.

**Optional — Hunter.io** (free tier: 25 lookups/month): Sign up at [hunter.io](https://hunter.io), then `export HUNTER_API_KEY="your_key"` before running with `--hunter`.

### Managing contacts

```bash
python manage.py add                # add a contact manually
python manage.py list               # list all contacts
python manage.py list --zip 11231   # filter by zip
python manage.py search "coffee"    # search across all fields
python manage.py stats              # summary counts by zip/role
python manage.py export             # export to CSV
python manage.py export --format emails  # "Name <email>" format for mail merge
```

## File Layout

| File | Purpose |
|------|---------|
| `yelp_businesses.csv` | Staging — all discovered businesses |
| `enriched_businesses.csv` | Staging + email scraping results |
| `contacts.csv` | Final contact database |
| `seed_nyc_opendata.py` | Step 1 — NYC Open Data seeder |
| `pull_yelp.py` | Step 2 — Yelp Fusion API puller |
| `find_emails.py` | Step 3 — Website email scraper + Hunter.io |
| `manage.py` | Contact database manager |

## Notes

- The `contacts.csv` file works in any spreadsheet app (Excel, Google Sheets, Numbers).
- Contacts without a first name can be filled in manually — many small business websites list the owner on their About page even if the email is generic (info@, hello@).
- For best results with fundraiser outreach, personalize emails with the owner's first name and reference their specific business.
