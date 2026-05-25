#!/usr/bin/env python3
"""
BikeNcar Competitor Scraper
============================
Run karo:  python bikencar_scraper.py
Zaroorat:  Python 3.7+  (pip install requests — agar nahi hai)

Kya karta hai:
- Sabhi 11 competitors ke sitemap.xml fetch karta hai
- Product/content URLs extract karta hai
- Category auto-detect karta hai
- bikencar_dashboard.html generate karta hai
- Browser mein automatically open karta hai
"""

import json
import re
import time
import os
import webbrowser
from datetime import datetime, timedelta
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError:
    print("requests library nahi mili. Install karo:")
    print("  pip install requests")
    exit(1)

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
TODAY = datetime.now().strftime("%Y-%m-%d")
OUTPUT_FILE = "bikencar_dashboard.html"
MAX_URLS_PER_SITE = 2000   # zyada chahiye toh badhao
REQUEST_DELAY = 0.5        # seconds between requests (polite scraping)
TIMEOUT = 15

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

COMPETITORS = {
    "cardekho": {
        "name": "CarDekho",
        "color": "#ef4444",
        "colorLight": "#fef2f2",
        "sitemaps": [
            "https://www.cardekho.com/sitemap.xml",
        ],
        "url_filters": ["/newcars/", "/newbikes/", "/cars/", "/bikes/", "/news/", "/tips-", "/electric-", "/comparison/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"launch|launched|upcoming", "New Launches"),
            (r"review|road.test|first.drive|long.term", "Review"),
            (r"vs|comparison|compare", "Comparison"),
            (r"electric|ev\b", "EV & Green"),
            (r"insurance|loan|finance|emi", "Insurance & Finance"),
            (r"best|top|guide|tips|advice", "Buying Advice"),
            (r"mileage|fuel|service|maintenance", "Fuel & Maintenance"),
        ],
    },
    "carwale": {
        "name": "CarWale",
        "color": "#f97316",
        "colorLight": "#fff7ed",
        "sitemaps": [
            "https://www.carwale.com/sitemap.xml",
        ],
        "url_filters": ["/news/", "/advice/", "/reviews/", "/comparisons/", "/new-cars/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"launch|launched|upcoming", "New Launches"),
            (r"review|road.test", "Review"),
            (r"vs|comparison", "Comparison"),
            (r"electric|ev\b", "EV & Green"),
            (r"insurance|loan", "Insurance & Finance"),
            (r"best|top|guide|advice", "Buying Advice"),
        ],
    },
    "zigwheels": {
        "name": "ZigWheels",
        "color": "#eab308",
        "colorLight": "#fefce8",
        "sitemaps": [
            "https://www.zigwheels.com/sitemap.xml",
        ],
        "url_filters": ["/magazine/", "/newbikes/", "/newcars/", "/comparisons/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"launch|launched|upcoming", "New Launches"),
            (r"review|road.test", "Review"),
            (r"vs|comparison", "Comparison"),
            (r"electric|ev\b", "EV & Green"),
            (r"best|top|guide", "Buying Advice"),
        ],
    },
    "cars24": {
        "name": "Cars24",
        "color": "#16a34a",
        "colorLight": "#f0fdf4",
        "sitemaps": [
            "https://www.cars24.com/sitemap.xml",
            "https://www.cars24.com/post-sitemap.xml",
        ],
        "url_filters": ["/post/", "/news/", "/blog/"],
        "cat_rules": [
            (r"price|valuation", "Price Update"),
            (r"launch|upcoming", "New Launches"),
            (r"review", "Review"),
            (r"sell|selling", "Selling Guide"),
            (r"electric|ev\b", "EV & Green"),
            (r"insurance|loan|emi", "Insurance & Finance"),
            (r"rc|noc|transfer|ownership", "Ownership & Legal"),
            (r"best|top|guide", "Buying Advice"),
        ],
    },
    "carandbike": {
        "name": "CarAndBike",
        "color": "#0ea5e9",
        "colorLight": "#f0f9ff",
        "sitemaps": [
            "https://www.carandbike.com/sitemap.xml",
        ],
        "url_filters": ["/news/", "/reviews/", "/features/", "/bikes/", "/cars/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"launch|launched|upcoming", "New Launches"),
            (r"review", "Review"),
            (r"electric|ev\b", "EV & Green"),
            (r"sales|report", "Industry News"),
            (r"best|top|guide", "Buying Advice"),
        ],
    },
    "91wheels": {
        "name": "91Wheels",
        "color": "#6366f1",
        "colorLight": "#eef2ff",
        "sitemaps": [
            "https://www.91wheels.com/sitemap.xml",
        ],
        "url_filters": ["/bikes/", "/news/", "/comparison/", "/features/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"launch|launched|upcoming", "New Launches"),
            (r"review", "Review"),
            (r"vs|comparison", "Comparison"),
            (r"electric|ev\b", "EV & Green"),
            (r"best|top|guide", "Buying Advice"),
        ],
    },
    "tractorjunction": {
        "name": "TractorJunction",
        "color": "#84cc16",
        "colorLight": "#f7fee7",
        "sitemaps": [
            "https://www.tractorjunction.com/sitemap.xml",
        ],
        "url_filters": ["/tractor-price/", "/upcoming-tractor/", "/tractor-review/", "/tractor-comparison/", "/blog/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"upcoming|launch", "New Launches"),
            (r"review", "Review"),
            (r"vs|comparison", "Comparison"),
            (r"electric", "EV & Green"),
            (r"loan|subsidy|finance", "Insurance & Finance"),
            (r"guide|tips|best", "Buying Advice"),
        ],
    },
    "v3cars": {
        "name": "V3Cars",
        "color": "#8b5cf6",
        "colorLight": "#f5f3ff",
        "sitemaps": [
            "https://www.v3cars.com/sitemap.xml",
        ],
        "url_filters": ["/news/", "/review/", "/compare/", "/upcoming-cars/", "/price-list/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"upcoming|launch", "New Launches"),
            (r"review", "Review"),
            (r"compare|vs", "Comparison"),
            (r"electric|ev\b", "EV & Green"),
            (r"best|top|guide", "Buying Advice"),
        ],
    },
    "bikeekho": {
        "name": "BikeEkho",
        "color": "#ec4899",
        "colorLight": "#fdf2f8",
        "sitemaps": [
            "https://www.bikeekho.com/sitemap.xml",
        ],
        "url_filters": ["/bikes/", "/news/", "/features/", "/comparison/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"upcoming|launch|launched", "New Launches"),
            (r"review", "Review"),
            (r"vs|comparison", "Comparison"),
            (r"electric|ev\b", "EV & Green"),
            (r"best|top|guide", "Buying Advice"),
        ],
    },
    "bikewale": {
        "name": "BikeWale",
        "color": "#14b8a6",
        "colorLight": "#f0fdfa",
        "sitemaps": [
            "https://www.bikewale.com/sitemap.xml",
        ],
        "url_filters": ["/news/", "/comparisons/", "/road-test/", "/upcoming-bikes/", "/bikes/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"upcoming|launch|launched", "New Launches"),
            (r"review|road.test", "Review"),
            (r"vs|comparison", "Comparison"),
            (r"electric|ev\b", "EV & Green"),
            (r"best|top|guide|mileage", "Buying Advice"),
        ],
    },
    "thebikejunction": {
        "name": "TheBikeJunction",
        "color": "#f59e0b",
        "colorLight": "#fffbeb",
        "sitemaps": [
            "https://www.thebikejunction.com/sitemap.xml",
        ],
        "url_filters": ["/bikes/", "/upcoming-bikes/", "/news/", "/reviews/", "/comparisons/"],
        "cat_rules": [
            (r"price", "Price Update"),
            (r"upcoming|launch|launched", "New Launches"),
            (r"review", "Review"),
            (r"vs|comparison", "Comparison"),
            (r"electric|ev\b", "EV & Green"),
            (r"best|top|guide", "Buying Advice"),
        ],
    },
}

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def make_session():
    s = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.mount("http://", HTTPAdapter(max_retries=retry))
    s.headers.update(HEADERS)
    return s

SESSION = make_session()

def fetch_url(url):
    try:
        r = SESSION.get(url, timeout=TIMEOUT)
        r.raise_for_status()
        return r.text
    except Exception as e:
        print(f"    ✗ Failed: {url[-60:]} — {e}")
        return None

def extract_date_from_url(url):
    m = re.search(r'/(\d{4})/(\d{2})/(\d{2})/', url)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m2 = re.search(r'[_-](\d{4})-(\d{2})-(\d{2})', url)
    if m2:
        return f"{m2.group(1)}-{m2.group(2)}-{m2.group(3)}"
    return None

def parse_date(s):
    if not s:
        return TODAY
    s = s.strip()[:10]
    if re.match(r'\d{4}-\d{2}-\d{2}', s):
        return s
    return TODAY

def slug_to_title(url):
    try:
        path = urlparse(url).path
        seg = [p for p in path.split("/") if p]
        if seg:
            last = seg[-1]
            last = re.sub(r'\.\w+$', '', last)
            return last.replace("-", " ").replace("_", " ").title()
    except:
        pass
    return url

def categorize(url, title, rules):
    text = (url + " " + (title or "")).lower()
    for pattern, cat in rules:
        if re.search(pattern, text):
            return cat
    return "General"

def passes_filter(url, filters):
    if not filters:
        return True
    return any(f in url for f in filters)

# ─────────────────────────────────────────────
# SITEMAP PARSER
# ─────────────────────────────────────────────

NS = {
    "sm":    "http://www.sitemaps.org/schemas/sitemap/0.9",
    "news":  "http://www.google.com/schemas/sitemap-news/0.9",
    "image": "http://www.google.com/schemas/sitemap-image/1.1",
}

def parse_sitemap(xml_text):
    """Returns (is_index, items)
    is_index=True  → items = list of child sitemap URLs
    is_index=False → items = list of {u, t, d}
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        print(f"    XML parse error: {e}")
        return False, []

    tag = root.tag.lower()

    # Sitemap index
    if "sitemapindex" in tag:
        children = []
        for sm in root:
            loc = None
            for child in sm:
                if child.tag.split("}")[-1] == "loc":
                    loc = child.text.strip() if child.text else None
            if loc and loc.endswith(".xml"):
                children.append(loc)
        return True, children

    # URL set
    entries = []
    for url_el in root:
        local = url_el.tag.split("}")[-1]
        if local != "url":
            continue
        loc = lastmod = title = pubdate = None
        for child in url_el:
            ctag = child.tag.split("}")[-1]
            if ctag == "loc":
                loc = (child.text or "").strip()
            elif ctag == "lastmod":
                lastmod = (child.text or "").strip()
            elif ctag == "title":
                title = (child.text or "").strip()
            elif ctag == "publication_date":
                pubdate = (child.text or "").strip()
        if not loc or not loc.startswith("http"):
            continue
        d = parse_date(lastmod or pubdate or extract_date_from_url(loc))
        entries.append({"u": loc, "t": title or "", "d": d})

    return False, entries

# ─────────────────────────────────────────────
# MAIN SCRAPER
# ─────────────────────────────────────────────

def scrape_competitor(key, comp):
    print(f"\n{'='*50}")
    print(f"  Scraping: {comp['name']}")
    print(f"{'='*50}")

    all_posts = []
    seen = set()

    def add_entries(entries, url_filters, cat_rules):
        added = 0
        for e in entries:
            u = e["u"]
            if u in seen:
                continue
            if not passes_filter(u, url_filters):
                continue
            seen.add(u)
            t = e["t"] or slug_to_title(u)
            d = e["d"] or TODAY
            c = categorize(u, t, cat_rules)
            all_posts.append({"u": u, "t": t, "d": d, "c": c})
            added += 1
        return added

    def process_sitemap(sitemap_url, depth=0):
        if depth > 2:
            return
        print(f"  {'  '*depth}→ {sitemap_url.split('/')[-1]}")
        xml = fetch_url(sitemap_url)
        if not xml:
            return
        time.sleep(REQUEST_DELAY)

        is_index, items = parse_sitemap(xml)

        if is_index:
            print(f"  {'  '*depth}  Index found — {len(items)} child sitemaps")
            # Filter relevant child sitemaps
            relevant = [s for s in items if any(
                kw in s.lower() for kw in
                ["news", "car", "bike", "tractor", "content", "article", "post", "review", "price"]
            )]
            if not relevant:
                relevant = items  # take all if no keyword match
            relevant = relevant[:8]  # max 8 sub-sitemaps
            for child_url in relevant:
                process_sitemap(child_url, depth + 1)
                time.sleep(REQUEST_DELAY)
        else:
            added = add_entries(items, comp["url_filters"], comp["cat_rules"])
            print(f"  {'  '*depth}  → {len(items)} URLs parsed, {added} added (total: {len(all_posts)})")

            if len(all_posts) >= MAX_URLS_PER_SITE:
                print(f"  Max limit ({MAX_URLS_PER_SITE}) reached.")

    for sm_url in comp["sitemaps"]:
        process_sitemap(sm_url)
        if len(all_posts) >= MAX_URLS_PER_SITE:
            break

    # Sort by date descending
    all_posts.sort(key=lambda x: x["d"], reverse=True)
    print(f"  ✅ {comp['name']}: {len(all_posts)} total posts scraped")
    return all_posts

# ─────────────────────────────────────────────
# BUILD DASHBOARD HTML
# ─────────────────────────────────────────────

def build_dashboard(db):
    total = sum(len(v) for v in db.values())
    fetched_sites = [k for k,v in db.items() if v]
    print(f"\nBuilding dashboard with {total} total URLs across {len(fetched_sites)} sites...")

    db_json = json.dumps(db, ensure_ascii=False, separators=(',', ':'))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BikeNcar Intel — {TODAY}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
:root{{
  --nav-w:228px;--topbar-h:52px;--white:#fff;--bg:#f4f5f7;
  --sidebar-bg:#0f172a;--sidebar-hover:#1e293b;
  --ink:#1a1f36;--ink2:#3c4257;--ink3:#6b7280;--ink4:#9ca3af;
  --border:#e5e7eb;--border2:#d1d5db;
  --green:#16a34a;--shadow-sm:0 1px 3px rgba(0,0,0,.08);--shadow:0 2px 8px rgba(0,0,0,.1);
  --radius:8px;--radius-sm:6px;--radius-lg:12px;
  --font:'Inter',system-ui,sans-serif;
}}
html,body{{height:100%;font-family:var(--font);font-size:14px;color:var(--ink);background:var(--bg)}}
.topbar{{position:fixed;top:0;left:0;right:0;height:var(--topbar-h);background:var(--white);border-bottom:1px solid var(--border);display:flex;align-items:center;padding:0 20px 0 0;z-index:1000}}
.topbar-logo{{width:var(--nav-w);flex-shrink:0;display:flex;align-items:center;gap:10px;padding:0 20px;border-right:1px solid var(--border);height:100%}}
.logo-icon{{width:32px;height:32px;background:linear-gradient(135deg,#ef4444,#b91c1c);border-radius:8px;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:16px}}
.logo-text{{font-size:14px;font-weight:700;color:var(--ink)}}.logo-text span{{color:#ef4444}}
.topbar-mid{{flex:1;display:flex;align-items:center;padding:0 24px}}
.topbar-search{{flex:1;max-width:440px;position:relative}}
.topbar-search input{{width:100%;height:36px;border:1px solid var(--border2);border-radius:var(--radius-sm);padding:0 12px 0 34px;font-size:13px;color:var(--ink);background:var(--bg);outline:none;font-family:var(--font)}}
.topbar-search input:focus{{border-color:#ef4444;background:#fff}}
.topbar-search .si{{position:absolute;left:10px;top:50%;transform:translateY(-50%);color:var(--ink4);font-size:13px}}
.topbar-right{{margin-left:auto;display:flex;align-items:center;gap:12px}}
.topbar-badge{{font-size:11px;font-weight:600;padding:3px 10px;border-radius:20px;background:#fef2f2;color:#ef4444;border:1px solid #fecaca}}
.topbar-status{{font-size:12px;color:var(--ink3);font-weight:500}}
.topbar-date{{font-size:12px;color:var(--ink3)}}
.sidenav{{position:fixed;top:var(--topbar-h);left:0;bottom:0;width:var(--nav-w);background:var(--sidebar-bg);overflow-y:auto;z-index:900;padding:10px 0}}
.nav-sec{{font-size:10px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;color:#475569;padding:14px 16px 5px}}
.nav-item{{display:flex;align-items:center;gap:9px;padding:7px 14px;cursor:pointer;transition:.12s;color:#94a3b8;font-size:13px;font-weight:500;border-left:3px solid transparent;margin:1px 0}}
.nav-item:hover{{background:var(--sidebar-hover);color:#e2e8f0}}
.nav-item.active{{background:rgba(239,68,68,.12);color:#fff;border-left-color:#ef4444}}
.nav-dot{{width:8px;height:8px;border-radius:50%;display:inline-block;flex-shrink:0}}
.nav-sub{{padding:4px 4px 4px 42px;font-size:12px;color:#475569;cursor:pointer;transition:.12s;display:block}}
.nav-sub:hover{{color:#94a3b8}}.nav-sub.active{{color:#ef4444;font-weight:500}}
.main-wrap{{margin-left:var(--nav-w);margin-top:var(--topbar-h);min-height:calc(100vh - var(--topbar-h))}}
.page-header{{background:var(--white);border-bottom:1px solid var(--border);padding:18px 28px 14px}}
.page-title{{font-size:21px;font-weight:700;color:var(--ink);margin-bottom:3px}}
.page-subtitle{{font-size:13px;color:var(--ink3);line-height:1.5}}
.content-area{{padding:22px 28px}}
.site-select-card{{background:var(--white);border-radius:var(--radius-lg);border:1px solid var(--border);padding:20px 24px;margin-bottom:18px;box-shadow:var(--shadow-sm)}}
.site-select-title{{font-size:14px;font-weight:600;color:var(--ink);margin-bottom:3px}}
.site-select-sub{{font-size:13px;color:var(--ink3);margin-bottom:16px}}
.competitor-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(175px,1fr));gap:9px;margin-bottom:14px}}
.comp-tile{{border:1.5px solid var(--border2);border-radius:var(--radius-sm);padding:10px 13px;cursor:pointer;transition:.15s;background:var(--white)}}
.comp-tile:hover{{border-color:#ef4444;background:#fef2f2}}
.comp-tile.active{{border-color:#ef4444;background:#fef2f2;box-shadow:0 0 0 3px rgba(239,68,68,.1)}}
.comp-tile.has-data{{border-color:#16a34a;background:#f0fdf4}}
.comp-tile.active.has-data{{border-color:#ef4444;background:#fef2f2}}
.ct-top{{display:flex;align-items:center;gap:7px;margin-bottom:3px}}
.ct-dot{{width:9px;height:9px;border-radius:50%;flex-shrink:0}}
.ct-name{{font-size:13px;font-weight:600;color:var(--ink)}}
.ct-url{{font-size:11px;color:var(--ink3)}}
.ct-count{{font-size:11px;margin-top:4px;font-weight:600}}
.controls-row{{display:flex;gap:9px;align-items:center;flex-wrap:wrap}}
.dq-btn{{font-size:12px;font-weight:500;padding:5px 11px;border:1px solid var(--border2);border-radius:20px;background:var(--white);color:var(--ink3);cursor:pointer;transition:.12s}}
.dq-btn:hover{{border-color:#ef4444;color:#ef4444}}.dq-btn.on{{background:#ef4444;color:#fff;border-color:#ef4444}}
.date-inp{{height:34px;padding:0 10px;border:1px solid var(--border2);border-radius:var(--radius-sm);font-size:12px;color:var(--ink);font-family:var(--font);outline:none;background:var(--white)}}
.btn-red{{height:37px;padding:0 18px;background:linear-gradient(135deg,#ef4444,#b91c1c);color:#fff;border:none;border-radius:var(--radius-sm);font-size:13px;font-weight:600;cursor:pointer;display:flex;align-items:center;gap:7px;font-family:var(--font);white-space:nowrap;box-shadow:var(--shadow-sm)}}
.btn-red:hover{{transform:translateY(-1px)}}
.stats-strip{{display:grid;grid-template-columns:repeat(4,1fr);gap:13px;margin-bottom:16px}}
.stat-card{{background:var(--white);border:1px solid var(--border);border-radius:var(--radius-lg);padding:15px 17px;box-shadow:var(--shadow-sm);position:relative;overflow:hidden}}
.stat-accent{{position:absolute;top:0;left:0;right:0;height:3px;border-radius:var(--radius-lg) var(--radius-lg) 0 0}}
.stat-icon{{width:32px;height:32px;border-radius:var(--radius-sm);display:flex;align-items:center;justify-content:center;font-size:15px;margin-bottom:9px}}
.stat-val{{font-size:24px;font-weight:700;color:var(--ink);line-height:1;margin-bottom:3px}}
.stat-lbl{{font-size:12px;color:var(--ink3);font-weight:500}}
.stat-delta{{font-size:11px;margin-top:3px;color:var(--ink3)}}.stat-delta.up{{color:var(--green)}}
.insight-card{{background:linear-gradient(135deg,#fef2f2,#fff7ed);border:1px solid #fecaca;border-radius:var(--radius-lg);padding:13px 17px;margin-bottom:16px;display:flex;gap:11px;align-items:flex-start;box-shadow:var(--shadow-sm)}}
.insight-icon{{width:32px;height:32px;background:#ef4444;border-radius:var(--radius-sm);display:flex;align-items:center;justify-content:center;font-size:16px;flex-shrink:0}}
.insight-title{{font-size:13px;font-weight:600;color:#991b1b;margin-bottom:2px}}
.insight-body{{font-size:13px;color:#7f1d1d;line-height:1.6}}
.highlight-grid{{display:grid;grid-template-columns:1fr 1fr;gap:13px;margin-bottom:16px}}
.card{{background:var(--white);border:1px solid var(--border);border-radius:var(--radius-lg);padding:17px 19px;box-shadow:var(--shadow-sm)}}
.card-full{{margin-bottom:16px}}
.card-hd{{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}}
.card-title{{font-size:14px;font-weight:600;color:var(--ink)}}
.card-sub{{font-size:12px;color:var(--ink3);margin-top:2px}}
.card-badge{{font-size:11px;font-weight:500;padding:2px 8px;border-radius:4px;border:1px solid}}
.hl-item{{padding:7px 0;border-bottom:1px solid var(--border)}}.hl-item:last-child{{border-bottom:none}}
.hl-item a{{font-size:12px;font-weight:600;color:var(--ink);text-decoration:none;display:block;line-height:1.4;margin-bottom:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.hl-item a:hover{{color:#ef4444;text-decoration:underline}}
.hl-meta{{display:flex;justify-content:space-between;align-items:center}}
.hl-date{{font-size:10px;color:var(--ink3)}}
.hl-tag{{font-size:10px;font-weight:600;padding:1px 6px;border-radius:3px}}
.two-col{{display:grid;grid-template-columns:1fr 280px;gap:13px;margin-bottom:16px}}
.tl-bars{{display:flex;align-items:flex-end;gap:4px;height:80px;padding-bottom:19px;overflow-x:auto}}
.tl-bw{{flex-shrink:0;min-width:18px;max-width:46px;flex:1;display:flex;flex-direction:column;align-items:center;position:relative;cursor:pointer}}
.tl-b{{width:100%;border-radius:3px 3px 0 0;min-height:3px;transition:.12s}}
.tl-v{{font-size:7px;color:var(--ink3);position:absolute;top:-12px;white-space:nowrap}}
.tl-l{{font-size:7px;color:var(--ink4);position:absolute;bottom:-16px;white-space:nowrap;transform:rotate(-30deg);transform-origin:top center}}
.cat-rows{{display:flex;flex-direction:column;gap:8px}}
.cat-r{{display:flex;flex-direction:column;gap:3px}}
.cat-r-meta{{display:flex;justify-content:space-between}}
.cat-r-name{{font-size:12px;color:var(--ink2);font-weight:500}}.cat-r-count{{font-size:11px;color:var(--ink3)}}
.cat-r-track{{height:5px;background:var(--bg);border-radius:3px;overflow:hidden}}
.cat-r-fill{{height:100%;border-radius:3px;transition:width .8s ease}}
.legend-list{{display:flex;flex-direction:column;gap:6px}}
.legend-row{{display:flex;align-items:center;gap:7px;padding:5px 0;border-bottom:1px solid var(--border)}}.legend-row:last-child{{border-bottom:none}}
.legend-dot{{width:8px;height:8px;border-radius:50%;flex-shrink:0}}
.legend-name{{font-size:12px;color:var(--ink2);flex:1}}
.legend-pct{{font-size:12px;color:var(--ink3);font-weight:500}}
.legend-count{{font-size:11px;color:var(--ink4);min-width:22px;text-align:right}}
.cluster-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(195px,1fr));gap:9px;margin-bottom:16px}}
.cluster-card{{background:var(--white);border:1px solid var(--border);border-radius:var(--radius-lg);padding:11px 13px;cursor:pointer;transition:.15s;box-shadow:var(--shadow-sm)}}
.cluster-card:hover{{border-color:#ef4444;transform:translateY(-1px)}}
.cc-hd{{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:5px}}
.cc-name{{font-size:13px;font-weight:600;color:var(--ink)}}
.cc-badge{{font-size:11px;font-weight:600;padding:1px 7px;border-radius:20px;background:#fef2f2;color:#ef4444}}
.cc-date{{font-size:11px;color:var(--ink3);margin-bottom:5px}}
.cc-tags{{display:flex;flex-wrap:wrap;gap:3px}}
.cc-tag{{font-size:10px;padding:2px 6px;border-radius:3px;background:var(--bg);color:var(--ink3)}}
.sec-hd{{display:flex;align-items:center;justify-content:space-between;margin-bottom:7px}}
.sec-hd-left{{display:flex;align-items:center;gap:8px}}
.sec-hd-title{{font-size:14px;font-weight:600;color:var(--ink)}}
.sec-hd-count{{font-size:11px;font-weight:600;padding:2px 8px;border-radius:20px;background:var(--bg);color:var(--ink3)}}
.table-toolbar{{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:7px}}
.tbl-srch-wrap{{position:relative;flex:1;min-width:180px}}
.sico{{position:absolute;left:9px;top:50%;transform:translateY(-50%);font-size:12px;color:var(--ink4)}}
.tbl-srch{{width:100%;height:32px;border:1px solid var(--border2);border-radius:var(--radius-sm);padding:0 10px 0 27px;font-size:13px;color:var(--ink);outline:none;font-family:var(--font);background:var(--white)}}
.tbl-srch:focus{{border-color:#ef4444}}
.tbl-sel{{height:32px;padding:0 8px;border:1px solid var(--border2);border-radius:var(--radius-sm);font-size:12px;color:var(--ink);outline:none;font-family:var(--font);background:var(--white);cursor:pointer}}
.tbl-action{{height:32px;padding:0 11px;border:1px solid var(--border2);border-radius:var(--radius-sm);font-size:12px;color:var(--ink2);background:var(--white);cursor:pointer;font-family:var(--font);font-weight:500}}
.tbl-action:hover{{border-color:#ef4444;color:#ef4444;background:#fef2f2}}
.filter-note{{font-size:12px;color:var(--ink3);margin-bottom:5px}}
.tbl-wrap{{background:var(--white);border:1px solid var(--border);border-radius:var(--radius-lg);overflow:hidden;box-shadow:var(--shadow-sm)}}
.tbl-head{{display:grid;grid-template-columns:34px 1fr 100px 140px;background:var(--bg);border-bottom:1px solid var(--border);padding:0 13px}}
.th-cell{{font-size:11px;font-weight:600;color:var(--ink3);padding:8px 6px;text-transform:uppercase;letter-spacing:.04em;cursor:pointer}}
.tr{{display:grid;grid-template-columns:34px 1fr 100px 140px;padding:0 13px;border-bottom:1px solid var(--border);align-items:center;transition:.1s}}
.tr:last-child{{border-bottom:none}}.tr:hover{{background:#fef2f2}}
.td-num{{font-size:12px;color:var(--ink4);padding:8px 6px}}
.td-url{{padding:8px 6px}}
.td-url a{{font-size:13px;color:var(--ink);text-decoration:none;font-weight:500;display:block;line-height:1.4}}
.td-url a:hover{{color:#ef4444;text-decoration:underline}}
.td-slug{{font-size:10px;color:var(--ink4);margin-top:2px;font-family:monospace;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:400px}}
.td-date{{font-size:12px;color:var(--ink3);padding:8px 6px}}
.td-cat{{padding:8px 6px}}
.cat-chip{{font-size:11px;font-weight:500;padding:2px 7px;border-radius:4px}}
.new-chip{{font-size:9px;font-weight:700;padding:1px 5px;border-radius:3px;background:#fef2f2;color:#ef4444;border:1px solid #fecaca;margin-left:5px;vertical-align:middle}}
.hot-chip{{font-size:9px;font-weight:700;padding:1px 5px;border-radius:3px;background:#fffbeb;color:#d97706;border:1px solid #fde68a;margin-left:5px;vertical-align:middle}}
.tbl-footer{{display:flex;align-items:center;justify-content:space-between;padding:8px 13px;background:var(--bg);border-top:1px solid var(--border);font-size:12px;color:var(--ink3)}}
.anim{{opacity:0;transform:translateY(8px);animation:fadeUp .3s ease forwards}}
.anim-1{{animation-delay:.05s}}.anim-2{{animation-delay:.1s}}.anim-3{{animation-delay:.15s}}.anim-4{{animation-delay:.2s}}
@keyframes fadeUp{{to{{opacity:1;transform:none}}}}
::-webkit-scrollbar{{width:5px;height:5px}}
::-webkit-scrollbar-thumb{{background:#e5e7eb;border-radius:3px}}
</style>
</head>
<body>
<div class="topbar">
  <div class="topbar-logo">
    <div class="logo-icon">🏍</div>
    <div class="logo-text">Bike<span>N</span>car <span style="color:var(--ink3);font-weight:400;font-size:11px">Intel</span></div>
  </div>
  <div class="topbar-mid">
    <div class="topbar-search">
      <span class="si">🔍</span>
      <input type="text" id="global-search" placeholder="Search competitor content…" oninput="globalSearch()">
    </div>
  </div>
  <div class="topbar-right">
    <span class="topbar-badge">Live Data · {TODAY}</span>
    <span class="topbar-status" id="topbar-status">{total} URLs</span>
    <span class="topbar-date" id="topbar-date"></span>
  </div>
</div>
<div class="sidenav">
  <div class="nav-sec">Dashboard</div>
  <div class="nav-item active"><span style="font-size:15px">📊</span> Competitor Intel</div>
  <div class="nav-sec">Competitors</div>
  <div class="nav-item" id="nav-cardekho" onclick="quickSite('cardekho')"><span class="nav-dot" style="background:#ef4444"></span> CarDekho</div>
  <div class="nav-item" id="nav-carwale" onclick="quickSite('carwale')"><span class="nav-dot" style="background:#f97316"></span> CarWale</div>
  <div class="nav-item" id="nav-zigwheels" onclick="quickSite('zigwheels')"><span class="nav-dot" style="background:#eab308"></span> ZigWheels</div>
  <div class="nav-item" id="nav-cars24" onclick="quickSite('cars24')"><span class="nav-dot" style="background:#16a34a"></span> Cars24</div>
  <div class="nav-item" id="nav-carandbike" onclick="quickSite('carandbike')"><span class="nav-dot" style="background:#0ea5e9"></span> CarAndBike</div>
  <div class="nav-item" id="nav-91wheels" onclick="quickSite('91wheels')"><span class="nav-dot" style="background:#6366f1"></span> 91Wheels</div>
  <div class="nav-item" id="nav-tractorjunction" onclick="quickSite('tractorjunction')"><span class="nav-dot" style="background:#84cc16"></span> TractorJunction</div>
  <div class="nav-item" id="nav-v3cars" onclick="quickSite('v3cars')"><span class="nav-dot" style="background:#8b5cf6"></span> V3Cars</div>
  <div class="nav-item" id="nav-bikeekho" onclick="quickSite('bikeekho')"><span class="nav-dot" style="background:#ec4899"></span> BikeEkho</div>
  <div class="nav-item" id="nav-bikewale" onclick="quickSite('bikewale')"><span class="nav-dot" style="background:#14b8a6"></span> BikeWale</div>
  <div class="nav-item" id="nav-thebikejunction" onclick="quickSite('thebikejunction')"><span class="nav-dot" style="background:#f59e0b"></span> TheBikeJunction</div>
  <div class="nav-sec">Date Range</div>
  <div class="nav-sub active" onclick="quickRange(7,this)">Last 7 days</div>
  <div class="nav-sub" onclick="quickRange(30,this)">Last 30 days</div>
  <div class="nav-sub" onclick="quickRange(90,this)">Last 90 days</div>
  <div class="nav-sub" onclick="quickRange(180,this)">Last 6 months</div>
  <div class="nav-sub" onclick="quickRange(0,this)">All time</div>
</div>
<div class="main-wrap">
  <div class="page-header">
    <div class="page-title">🏍 BikeNcar — Competitor Intelligence</div>
    <div class="page-subtitle">Live data scraped on {TODAY} · {total} total URLs across {len(fetched_sites)} competitors · Competitor select karo aur date range set karo</div>
  </div>
  <div class="content-area">
    <div class="site-select-card">
      <div class="site-select-title">Select Competitor</div>
      <div class="site-select-sub">Har tile pe click karo — data already loaded hai, koi fetch nahi karni</div>
      <div class="competitor-grid" id="comp-grid"></div>
      <div class="controls-row">
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button class="dq-btn on" onclick="setRange(7,this)">7 days</button>
          <button class="dq-btn" onclick="setRange(30,this)">30 days</button>
          <button class="dq-btn" onclick="setRange(90,this)">90 days</button>
          <button class="dq-btn" onclick="setRange(180,this)">6 months</button>
          <button class="dq-btn" onclick="setRange(0,this)">All time</button>
        </div>
        <input type="date" class="date-inp" id="df">
        <span style="font-size:12px;color:var(--ink3)">→</span>
        <input type="date" class="date-inp" id="dt">
        <button class="btn-red" onclick="showAnalysis()">📊 Show Analysis</button>
      </div>
    </div>
    <div id="results-area"></div>
  </div>
</div>
<script>
const DB = {db_json};
const COMP_META = {{
  cardekho:      {{name:'CarDekho',      color:'#ef4444',colorLight:'#fef2f2'}},
  carwale:       {{name:'CarWale',       color:'#f97316',colorLight:'#fff7ed'}},
  zigwheels:     {{name:'ZigWheels',     color:'#eab308',colorLight:'#fefce8'}},
  cars24:        {{name:'Cars24',        color:'#16a34a',colorLight:'#f0fdf4'}},
  carandbike:    {{name:'CarAndBike',    color:'#0ea5e9',colorLight:'#f0f9ff'}},
  '91wheels':    {{name:'91Wheels',      color:'#6366f1',colorLight:'#eef2ff'}},
  tractorjunction:{{name:'TractorJunction',color:'#84cc16',colorLight:'#f7fee7'}},
  v3cars:        {{name:'V3Cars',        color:'#8b5cf6',colorLight:'#f5f3ff'}},
  bikeekho:      {{name:'BikeEkho',      color:'#ec4899',colorLight:'#fdf2f8'}},
  bikewale:      {{name:'BikeWale',      color:'#14b8a6',colorLight:'#f0fdfa'}},
  thebikejunction:{{name:'TheBikeJunction',color:'#f59e0b',colorLight:'#fffbeb'}},
}};
const CC={{
  'New Launches':{{bg:'#fef2f2',fg:'#ef4444'}},'Price Update':{{bg:'#fff7ed',fg:'#c2410c'}},
  'Review':{{bg:'#eff6ff',fg:'#1e40af'}},'Comparison':{{bg:'#f5f3ff',fg:'#5b21b6'}},
  'Buying Advice':{{bg:'#f0fdf4',fg:'#166534'}},'EV & Green':{{bg:'#ecfdf5',fg:'#065f46'}},
  'Insurance & Finance':{{bg:'#fffbeb',fg:'#92400e'}},'Industry News':{{bg:'#f0f9ff',fg:'#0369a1'}},
  'Selling Guide':{{bg:'#f0fdfa',fg:'#115e59'}},'Ownership & Legal':{{bg:'#fef9c3',fg:'#713f12'}},
  'Fuel & Maintenance':{{bg:'#fef3c7',fg:'#78350f'}},'General':{{bg:'#f9fafb',fg:'#374151'}},
}};
const COLORS=['#ef4444','#f97316','#eab308','#16a34a','#0ea5e9','#6366f1','#ec4899','#14b8a6','#8b5cf6','#84cc16','#f59e0b'];
function cs(c){{const s=CC[c]||{{bg:'#f9fafb',fg:'#374151'}};return`background:${{s.bg}};color:${{s.fg}}`}}
function cc(c,i){{return(CC[c]||{{fg:COLORS[i%COLORS.length]}}).fg}}
function esc(s){{return(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}}
function diffDays(a,b){{return Math.max(1,Math.ceil((new Date(b)-new Date(a))/864e5))}}
const TODAY='{TODAY}';
let CUR=Object.keys(DB).find(k=>DB[k]&&DB[k].length)||'cardekho';
let ALL=[],FILT=[],SC='d',SD=-1,SHOWALL=false;

function renderTiles(){{
  document.getElementById('comp-grid').innerHTML=Object.entries(COMP_META).map(([k,c])=>{{
    const count=(DB[k]||[]).length;
    return`<div class="comp-tile ${{k===CUR?'active ':''}}${{count?'has-data':''}}" id="tile-${{k}}" onclick="selectComp('${{k}}')">
      <div class="ct-top"><span class="ct-dot" style="background:${{c.color}}"></span><span class="ct-name">${{c.name}}</span></div>
      <div class="ct-url">${{Object.keys(DB).includes(k)?'✅ ':''}}${{k}}.com</div>
      <div class="ct-count" style="color:${{count?'#16a34a':'var(--ink4)'}}">${{count?count+' pages scraped':'No data'}}</div>
    </div>`;
  }}).join('');
}}
function selectComp(k){{
  if(!DB[k]||!DB[k].length){{alert(k+' ka data available nahi hai.');return;}}
  CUR=k;
  document.querySelectorAll('.comp-tile').forEach(t=>{{
    const tk=t.id.replace('tile-','');
    t.className='comp-tile '+((DB[tk]||[]).length?'has-data ':'')+( tk===k?'active':'');
  }});
  updateNavHighlight();showAnalysis();
}}
function quickSite(k){{selectComp(k);}}
function updateNavHighlight(){{Object.keys(COMP_META).forEach(k=>{{const el=document.getElementById('nav-'+k);if(el)el.classList.toggle('active',k===CUR);}});}}
function setRange(n,btn){{
  document.querySelectorAll('.dq-btn').forEach(b=>b.classList.remove('on'));
  if(btn)btn.classList.add('on');
  document.querySelectorAll('.nav-sub').forEach(s=>{{
    const t=s.textContent.trim();
    const m=(n===7&&t==='Last 7 days')||(n===30&&t==='Last 30 days')||(n===90&&t==='Last 90 days')||(n===180&&t==='Last 6 months')||(n===0&&t==='All time');
    s.classList.toggle('active',m);
  }});
  document.getElementById('dt').value=TODAY;
  if(!n){{document.getElementById('df').value='2018-01-01';return;}}
  const fr=new Date(TODAY);fr.setDate(fr.getDate()-n);
  document.getElementById('df').value=fr.toISOString().slice(0,10);
}}
function quickRange(n,el){{
  if(el){{document.querySelectorAll('.nav-sub').forEach(s=>s.classList.remove('active'));el.classList.add('active');}}
  setRange(n);
  document.querySelectorAll('.dq-btn').forEach(b=>{{
    const t=b.textContent.trim();
    b.classList.toggle('on',(n===7&&t==='7 days')||(n===30&&t==='30 days')||(n===90&&t==='90 days')||(n===180&&t==='6 months')||(n===0&&t==='All time'));
  }});
  showAnalysis();
}}
function showAnalysis(){{
  const posts=DB[CUR]||[];
  if(!posts.length){{alert('Data nahi mila is competitor ka.');return;}}
  const fr=document.getElementById('df').value;
  const to=document.getElementById('dt').value;
  ALL=posts.filter(p=>{{if(!p.d)return false;if(fr&&p.d<fr)return false;if(to&&p.d>to)return false;return true;}});
  FILT=[...ALL];SHOWALL=false;SC='d';SD=-1;
  document.getElementById('topbar-status').textContent=`${{ALL.length}} posts in range`;
  renderAll(fr,to);
}}
function renderAll(fr,to){{
  const comp=COMP_META[CUR];
  const days=fr&&to?diffDays(fr,to):30;
  const apd=(ALL.length/Math.max(days,1)).toFixed(1);
  const cats={{}};ALL.forEach(p=>cats[p.c]=(cats[p.c]||0)+1);
  const topCat=Object.entries(cats).sort((a,b)=>b[1]-a[1])[0]?.[0]||'—';
  const clusters=detectClusters(ALL);
  const tl=buildTL(ALL);
  const priceItems=ALL.filter(p=>p.c==='Price Update');
  const launchItems=ALL.filter(p=>p.c==='New Launches');
  let insight='';
  if(priceItems.length||launchItems.length){{insight=`<strong>${{comp.name}}</strong> ne <strong>${{priceItems.length}} price updates</strong> aur <strong>${{launchItems.length}} new launch pages</strong> add kiye hain. Inhe bikencar.com pe mirror karo.`;}}
  else if(ALL.length){{insight=`<strong>${{comp.name}}</strong>: <strong>${{ALL.length}} pages</strong> (${{fr||'start'}} → ${{to}}) — avg <strong>${{apd}}/day</strong>. Biggest focus: <strong>${{topCat}}</strong>.`;}}
  document.getElementById('results-area').innerHTML=`
${{insight?`<div class="insight-card anim"><div class="insight-icon">💡</div><div><div class="insight-title">Intelligence — ${{comp.name}}</div><div class="insight-body">${{insight}}</div></div></div>`:''}}
<div class="stats-strip anim anim-1">
  <div class="stat-card"><div class="stat-accent" style="background:${{comp.color}}"></div><div class="stat-icon" style="background:${{comp.colorLight}}">📰</div><div class="stat-val" id="sv0">—</div><div class="stat-lbl">Pages in Range</div><div class="stat-delta">${{fr}} → ${{to}}</div></div>
  <div class="stat-card"><div class="stat-accent" style="background:#ef4444"></div><div class="stat-icon" style="background:#fef2f2">💰</div><div class="stat-val">${{priceItems.length}}</div><div class="stat-lbl">Price Updates</div><div class="stat-delta ${{priceItems.length>3?'up':''}}">Mirror on bikencar.com</div></div>
  <div class="stat-card"><div class="stat-accent" style="background:#16a34a"></div><div class="stat-icon" style="background:#f0fdf4">🚀</div><div class="stat-val">${{launchItems.length}}</div><div class="stat-lbl">New Launches</div><div class="stat-delta up">Cover these now</div></div>
  <div class="stat-card"><div class="stat-accent" style="background:#7c3aed"></div><div class="stat-icon" style="background:#f5f3ff">🗂</div><div class="stat-val">${{Object.keys(cats).length}}</div><div class="stat-lbl">Categories</div><div class="stat-delta">Top: ${{topCat}}</div></div>
</div>
${{(priceItems.length||launchItems.length)?`<div class="highlight-grid anim anim-2">
  ${{priceItems.length?`<div class="card"><div class="card-hd"><div><div class="card-title">💰 Price Updates</div><div class="card-sub">Inhe bikencar.com pe update karo</div></div><span class="card-badge" style="border-color:#fecaca;color:#ef4444;background:#fef2f2">${{priceItems.length}}</span></div>${{priceItems.slice(0,10).map(p=>`<div class="hl-item"><a href="${{esc(p.u)}}" target="_blank">${{esc(p.t)}}</a><div class="hl-meta"><span class="hl-date">${{p.d}}</span><span class="hl-tag" style="background:#fef2f2;color:#ef4444">Update ↑</span></div></div>`).join('')}}${{priceItems.length>10?`<div style="font-size:11px;color:var(--ink3);padding-top:6px;text-align:center">+${{priceItems.length-10}} more below</div>`:''}}</div>`:'<div></div>'}}
  ${{launchItems.length?`<div class="card"><div class="card-hd"><div><div class="card-title">🚀 New Launches</div><div class="card-sub">Bikencar.com pe create karo</div></div><span class="card-badge" style="border-color:#bbf7d0;color:#16a34a;background:#f0fdf4">${{launchItems.length}}</span></div>${{launchItems.slice(0,10).map(p=>`<div class="hl-item"><a href="${{esc(p.u)}}" target="_blank">${{esc(p.t)}}</a><div class="hl-meta"><span class="hl-date">${{p.d}}</span><span class="hl-tag" style="background:#f0fdf4;color:#16a34a">Cover Now</span></div></div>`).join('')}}${{launchItems.length>10?`<div style="font-size:11px;color:var(--ink3);padding-top:6px;text-align:center">+${{launchItems.length-10}} more below</div>`:''}}</div>`:'<div></div>'}}
</div>`:''}
<div class="two-col anim anim-2">
  <div class="card"><div class="card-hd"><div><div class="card-title">Publishing Timeline</div><div class="card-sub">Posts per ${{tl.gb}}</div></div><span class="card-badge" style="border-color:${{comp.color}}30;color:${{comp.color}};background:${{comp.colorLight}}">${{comp.name}}</span></div>${{renderTL(tl.data,comp.color)}}</div>
  <div class="card"><div class="card-hd"><div><div class="card-title">Category Breakdown</div><div class="card-sub">${{Object.keys(cats).length}} types</div></div></div>${{renderLegend(cats,ALL.length)}}</div>
</div>
<div class="card card-full anim anim-2"><div class="card-hd"><div><div class="card-title">Category Distribution</div><div class="card-sub">Competitor kya cover kar raha hai — bikencar.com ke liye gaps dhundho</div></div></div>${{renderCatBars(cats,comp.color)}}</div>
${{clusters.length?`<div class="sec-hd anim anim-3"><div class="sec-hd-left"><div class="sec-hd-title">Content Clusters</div><span class="sec-hd-count">${{clusters.length}}</span></div></div><div class="cluster-grid anim anim-3">${{clusters.map(cl=>`<div class="cluster-card" onclick="filterCluster('${{esc(cl.kw)}}')"><div class="cc-hd"><div class="cc-name">${{esc(cl.name)}}</div><span class="cc-badge">${{cl.posts.length}}</span></div><div class="cc-date">Latest: ${{cl.posts[0]?.d||''}}</div><div class="cc-tags">${{cl.posts.slice(0,3).map(p=>`<span class="cc-tag">${{esc(p.t?.slice(0,22)||'')}}</span>`).join('')}}</div></div>`).join('')}}</div>`:''}}
<div class="sec-hd anim anim-4"><div class="sec-hd-left"><div class="sec-hd-title">All Pages</div><span class="sec-hd-count" id="tc">${{ALL.length}}</span></div></div>
<div class="table-toolbar anim anim-4">
  <div class="tbl-srch-wrap"><span class="sico">🔍</span><input class="tbl-srch" id="tbl-srch" placeholder="Search title, URL, category…" oninput="applyF()"></div>
  <select class="tbl-sel" id="cat-sel" onchange="applyF()"><option value="">All categories</option>${{Object.keys(cats).sort().map(c=>`<option value="${{esc(c)}}">${{esc(c)}} (${{cats[c]}})</option>`).join('')}}</select>
  <button class="tbl-action" onclick="cpAll()">📋 Copy URLs</button>
  <button class="tbl-action" onclick="dlCSV()">⬇ CSV</button>
</div>
<div class="filter-note" id="fn"></div>
<div class="tbl-wrap anim anim-4">
  <div class="tbl-head"><div class="th-cell">#</div><div class="th-cell" onclick="srt('t')">Title / URL ↕</div><div class="th-cell" onclick="srt('d')">Date ↕</div><div class="th-cell">Category</div></div>
  <div class="tbl-body" id="tbl-body"></div>
  <div class="tbl-footer" id="tbl-ft" style="display:none"><span id="ft-txt"></span><button class="tbl-action" onclick="seeAll()">Show all</button></div>
</div>`;
  animN('sv0',ALL.length);renderTable();
}}
function buildTL(data){{
  const cnt={{}};data.forEach(p=>cnt[p.d]=(cnt[p.d]||0)+1);
  const dates=Object.keys(cnt).sort();
  if(!dates.length)return{{data:[],gb:'day'}};
  const span=dates.length>1?(new Date(dates[dates.length-1])-new Date(dates[0]))/864e5:0;
  if(span>50){{const wks={{}};data.forEach(p=>{{const d=new Date(p.d);d.setDate(d.getDate()-d.getDay());const k=d.toISOString().slice(0,10);wks[k]=(wks[k]||0)+1;}});return{{data:Object.entries(wks).sort((a,b)=>a[0].localeCompare(b[0])).slice(-22).map(([d,v])=>{{return{{l:d.slice(5),v}}}}),gb:'week'}};}}
  return{{data:dates.slice(-28).map(d=>{{return{{l:d.slice(5),v:cnt[d]}}}}).gb:'day'}};
}}
function renderTL(data,color){{
  if(!data.length)return`<div style="padding:22px;text-align:center;color:var(--ink4);font-size:13px">No data in range</div>`;
  const mx=Math.max(...data.map(d=>d.v),1);
  return`<div class="tl-bars">${{data.map(d=>`<div class="tl-bw" title="${{d.l}}: ${{d.v}}"><div class="tl-b" style="height:${{Math.max(3,Math.round(d.v/mx*75))}}px;background:${{color}}33" onmouseover="this.style.background='${{color}}'" onmouseout="this.style.background='${{color}}33'">${{d.v>0?`<span class="tl-v">${{d.v}}</span>`:''}}</div><div class="tl-l">${{d.l}}</div></div>`).join('')}}</div>`;
}}
function renderCatBars(cats,color){{
  const sorted=Object.entries(cats).sort((a,b)=>b[1]-a[1]).slice(0,8);
  const mx=Math.max(...sorted.map(e=>e[1]),1);
  return`<div class="cat-rows">${{sorted.map(([c,n],i)=>`<div class="cat-r"><div class="cat-r-meta"><span class="cat-r-name">${{esc(c)}}</span><span class="cat-r-count">${{n}}</span></div><div class="cat-r-track"><div class="cat-r-fill" style="width:${{Math.round(n/mx*100)}}%;background:${{cc(c,i)}}"></div></div></div>`).join('')}}</div>`;
}}
function renderLegend(cats,total){{
  const sorted=Object.entries(cats).sort((a,b)=>b[1]-a[1]).slice(0,7);
  return`<div class="legend-list">${{sorted.map(([c,n],i)=>`<div class="legend-row"><span class="legend-dot" style="background:${{cc(c,i)}}"></span><span class="legend-name">${{esc(c)}}</span><span class="legend-pct">${{Math.round(n/total*100)}}%</span><span class="legend-count">${{n}}</span></div>`).join('')}}</div>`;
}}
function detectClusters(data){{
  const kw={{}};
  data.forEach(p=>{{try{{const parts=new URL(p.u).pathname.split('/').filter(s=>s.length>4&&!/^\d+$/.test(s)&&!/\.(html|htm)$/.test(s));parts.forEach(s=>{{kw[s]=(kw[s]||0)+1;}});}}catch(e){{}}}});
  return Object.entries(kw).filter(([,v])=>v>=3).sort((a,b)=>b[1]-a[1]).slice(0,8).map(([k])=>{{const posts=data.filter(p=>p.u.includes('/'+k+'/')||p.u.includes('/'+k+'-')).slice(0,8);if(posts.length<2)return null;return{{kw:k,name:k.replace(/-/g,' ').replace(/\b\w/g,c=>c.toUpperCase()),posts}};}}).filter(Boolean);
}}
function filterCluster(kw){{const s=document.getElementById('tbl-srch');if(s){{s.value=kw.replace(/-/g,' ');applyF();}}document.getElementById('tbl-body')?.scrollIntoView({{behavior:'smooth',block:'start'}});}}
function applyF(){{
  const q=(document.getElementById('tbl-srch')?.value||'').toLowerCase();
  const cat=document.getElementById('cat-sel')?.value||'';
  FILT=ALL.filter(p=>{{if(q&&!p.u.toLowerCase().includes(q)&&!p.t.toLowerCase().includes(q)&&!p.c.toLowerCase().includes(q))return false;if(cat&&p.c!==cat)return false;return true;}});
  SHOWALL=false;
  const fn=document.getElementById('fn');if(fn)fn.textContent=(q||cat)?`Showing ${{FILT.length}} of ${{ALL.length}}`:'';
  const tc=document.getElementById('tc');if(tc)tc.textContent=(q||cat)?`${{FILT.length}} filtered`:`${{ALL.length}}`;
  renderTable();
}}
function srt(col){{if(SC===col)SD*=-1;else SC=col;renderTable();}}
function seeAll(){{SHOWALL=true;renderTable();}}
function renderTable(){{
  const sorted=[...FILT].sort((a,b)=>SC==='d'?SD*b.d.localeCompare(a.d):SD*a.t.localeCompare(b.t));
  const display=SHOWALL?sorted:sorted.slice(0,200);
  const body=document.getElementById('tbl-body');if(!body)return;
  const cut7=new Date(TODAY);cut7.setDate(cut7.getDate()-7);const c7=cut7.toISOString().slice(0,10);
  body.innerHTML=display.map((p,i)=>`<div class="tr"><div class="td-num">${{i+1}}</div><div class="td-url"><a href="${{esc(p.u)}}" target="_blank" rel="noopener">${{esc(p.t||p.u)}}${{p.d>=c7?'<span class="new-chip">NEW</span>':''}}${{p.c==='Price Update'?'<span class="hot-chip">💰</span>':p.c==='New Launches'?'<span class="hot-chip">🚀</span>':''}}</a><div class="td-slug">${{esc(p.u)}}</div></div><div class="td-date">${{p.d}}</div><div class="td-cat"><span class="cat-chip" style="${{cs(p.c)}}">${{esc(p.c)}}</span></div></div>`).join('');
  const ft=document.getElementById('tbl-ft');
  if(ft){{if(!SHOWALL&&sorted.length>200){{document.getElementById('ft-txt').textContent=`Showing 200 of ${{sorted.length}}`;ft.style.display='flex';}}else ft.style.display='none';}}
}}
function cpAll(){{const txt=FILT.map(p=>p.u).join('\\n');navigator.clipboard.writeText(txt).catch(()=>{{const t=document.createElement('textarea');t.value=txt;document.body.appendChild(t);t.select();document.execCommand('copy');t.remove();}});const b=event.currentTarget,o=b.innerHTML;b.innerHTML='✅ Copied!';setTimeout(()=>b.innerHTML=o,1800);}}
function dlCSV(){{const rows=FILT.map(p=>`"${{esc(p.u)}}","${{esc(p.t)}}","${{p.d}}","${{esc(p.c)}}"`).join('\\n');const blob=new Blob(['URL,Title,Date,Category\\n'+rows],{{type:'text/csv'}});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`bikencar_${{CUR}}_{TODAY}.csv`;a.click();}}
function animN(id,n){{const el=document.getElementById(id);if(!el)return;let c=0;const s=Math.ceil(n/25);const iv=setInterval(()=>{{c=Math.min(c+s,n);el.textContent=c.toLocaleString();if(c>=n)clearInterval(iv);}},28);}}
function globalSearch(){{const q=document.getElementById('global-search').value.toLowerCase();if(!ALL.length)return;FILT=q?ALL.filter(p=>p.u.toLowerCase().includes(q)||p.t.toLowerCase().includes(q)||p.c.toLowerCase().includes(q)):[...ALL];const si=document.getElementById('tbl-srch');if(si)si.value=q;renderTable();}}
(()=>{{
  document.getElementById('topbar-date').textContent=new Date().toLocaleDateString('en-IN',{{day:'numeric',month:'short',year:'numeric'}});
  setRange(7);document.querySelector('.dq-btn').classList.add('on');
  renderTiles();updateNavHighlight();
  if(DB[CUR]&&DB[CUR].length)showAnalysis();
}})();
</script>
</body>
</html>"""
    return html

# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    print("=" * 55)
    print("  BikeNcar Competitor Scraper")
    print(f"  Date: {TODAY}")
    print("=" * 55)

    # Ask which competitors to scrape
    print("\nKaunse competitors scrape karein?")
    print("  1. Sab 11 (recommended, ~5-8 min)")
    print("  2. Sirf Bikes (BikeWale, BikeEkho, ZigWheels, 91Wheels, TheBikeJunction)")
    print("  3. Sirf Cars (CarDekho, CarWale, Cars24, CarAndBike, V3Cars)")
    print("  4. Ek specific competitor")
    print("  5. Sab (fast mode — sirf root sitemap, no sub-sitemaps)")

    choice = input("\nChoice (1-5, default=1): ").strip() or "1"

    bike_keys = ["bikewale", "bikeekho", "zigwheels", "91wheels", "thebikejunction"]
    car_keys  = ["cardekho", "carwale", "cars24", "carandbike", "v3cars"]
    all_keys  = list(COMPETITORS.keys())

    if choice == "2":
        keys_to_scrape = bike_keys
    elif choice == "3":
        keys_to_scrape = car_keys
    elif choice == "4":
        print("\nAvailable:", ", ".join(all_keys))
        k = input("Competitor key daalo: ").strip().lower()
        keys_to_scrape = [k] if k in COMPETITORS else all_keys
    else:
        keys_to_scrape = all_keys

    db = {k: [] for k in all_keys}

    for i, key in enumerate(keys_to_scrape):
        print(f"\n[{i+1}/{len(keys_to_scrape)}]", end="")
        try:
            posts = scrape_competitor(key, COMPETITORS[key])
            db[key] = posts
        except Exception as e:
            print(f"  ❌ Error scraping {key}: {e}")
        time.sleep(1)

    # Build and save dashboard
    print(f"\n{'='*55}")
    print("Building dashboard HTML...")
    html = build_dashboard(db)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(html)

    total = sum(len(v) for v in db.values())
    print(f"\n✅ Done! {total} total URLs scraped")
    print(f"📄 Dashboard saved: {os.path.abspath(OUTPUT_FILE)}")

    # Summary
    print("\n📊 Summary:")
    for key in keys_to_scrape:
        count = len(db[key])
        status = "✅" if count > 0 else "❌"
        print(f"   {status} {COMPETITORS[key]['name']:20s}: {count} pages")

    # Open in browser
    print(f"\n🌐 Browser mein open kar raha hoon...")
    webbrowser.open(f"file://{os.path.abspath(OUTPUT_FILE)}")
    print("Done! Dashboard browser mein khul gaya.")

if __name__ == "__main__":
    main()
