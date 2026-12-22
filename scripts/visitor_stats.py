#!/usr/bin/env python3
"""Write data/visitors.json with the site's GoatCounter visitor and country totals.

Runs in the GitHub Pages deploy workflow. The GoatCounter site code is read from the
<meta name="goatcounter"> tag in index.html, and the API token from the GOATCOUNTER_TOKEN
environment variable (a repository secret), so the token never reaches the public page.
If the API can't be reached, the copy on the live site is kept, so the badge never resets.
"""

import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "visitors.json"
LIVE = "https://berkcoder.github.io/microplastics-map/data/visitors.json"
START = "2026-01-01T00:00:00Z"


def site_code():
    m = re.search(r'<meta name="goatcounter" content="([a-z0-9-]*)"', (ROOT / "index.html").read_text(encoding="utf-8"))
    return m.group(1) if m else ""


def api(code, token, path, **query):
    url = f"https://{code}.goatcounter.com/api/v0/{path}?" + urllib.parse.urlencode(query)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def from_api(code, token):
    end = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1)
    span = {"start": START, "end": end.strftime("%Y-%m-%dT%H:%M:%SZ")}
    total = api(code, token, "stats/total", **span)["total"]
    countries, offset = set(), 0
    while True:
        page = api(code, token, "stats/locations", limit=100, offset=offset, **span)
        for s in page.get("stats", []):
            cc = str(s.get("id") or "").split("-")[0].strip().upper()
            if cc and s.get("count", 0) > 0:
                countries.add(cc)
        if not page.get("more") or not page.get("stats"):
            break
        offset += len(page["stats"])
    return {"visitors": int(total), "countries": len(countries), "updated": end.strftime("%Y-%m-%d")}


def from_live_site():
    with urllib.request.urlopen(LIVE, timeout=30) as r:
        return json.load(r)


def main():
    code, token = site_code(), os.environ.get("GOATCOUNTER_TOKEN", "").strip()
    stats = None
    if code and token:
        try:
            stats = from_api(code, token)
        except Exception as e:  # keep deploying the site even if GoatCounter is down
            print(f"GoatCounter API failed: {e}", file=sys.stderr)
    else:
        print("No GoatCounter site code or GOATCOUNTER_TOKEN; skipping the API.", file=sys.stderr)
    if stats is None:
        try:
            stats = from_live_site()
            print("Kept the visitor numbers from the live site.")
        except Exception as e:
            print(f"No earlier visitor numbers either ({e}); the badge stays hidden.", file=sys.stderr)
            return
    OUT.write_text(json.dumps(stats) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {stats}")


if __name__ == "__main__":
    main()
