"""Bounty Radar - lists fresh, low-competition GitHub bounty issues.

Only queries sources that have a track record of actually paying
(Algora's official bot, Expensify Help Wanted, tscircuit), and drops
known spam / honeypot "bounty" orgs.

Usage:
    python bounty_radar.py                 # defaults: last 14 days, <= 8 comments
    python bounty_radar.py --days 7 --max-comments 5

Optional: set GITHUB_TOKEN (e.g. from `gh auth token`) to raise the
GitHub search rate limit from 10 to 30 requests/minute.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://api.github.com/search/issues"

# Sources with a real payout track record.
# strict=True  -> apply "unassigned + few comments" filters.
# strict=False -> Expensify always pre-assigns internal reviewers and is
#                 proposal-based, so show everything and let you judge.
SOURCES = {
    "Algora (verified bot)": ("commenter:algora-pbc[bot]", True),
    "Expensify $250 (proposal-based)": ('repo:Expensify/App label:"Help Wanted"', False),
    "tscircuit": ('org:tscircuit label:"\U0001F48E Bounty"', True),
}

# Orgs seen posting fake/unescrowed "bounties" or AI-bait issues.
BLOCKLIST = {
    "securebananalabs",
    "unsafelabs",
    "alfrexo95",
    "zhangjiayang6835-cyber",
    "relayhop",
}


def search(query: str, token: str | None) -> list[dict]:
    url = f"{API}?{urllib.parse.urlencode({'q': query, 'sort': 'created', 'order': 'desc', 'per_page': 30})}"
    req = urllib.request.Request(url, headers={
        "User-Agent": "bounty-radar",
        "Accept": "application/vnd.github+json",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    })
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp).get("items", [])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=14, help="only issues created in the last N days")
    ap.add_argument("--max-comments", type=int, default=8, help="skip crowded issues")
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    since = (dt.date.today() - dt.timedelta(days=args.days)).isoformat()
    found = 0

    for name, (src, strict) in SOURCES.items():
        query = f"{src} is:issue is:open created:>={since}"
        if strict:
            query += f" no:assignee comments:<={args.max_comments}"
        try:
            items = search(query, token)
        except Exception as exc:  # network / rate-limit errors
            print(f"\n[{name}] error: {exc}", file=sys.stderr)
            continue

        rows = []
        for it in items:
            owner = it["repository_url"].rsplit("/", 2)[-2].lower()
            if owner in BLOCKLIST:
                continue
            rows.append(it)

        print(f"\n=== {name} ({len(rows)}) ===")
        for it in rows:
            labels = ", ".join(l["name"] for l in it.get("labels", []))
            print(f"- [{it['comments']} comments | {it['created_at'][:10]}] {it['title']}")
            print(f"  {it['html_url']}" + (f"\n  labels: {labels}" if labels else ""))
        found += len(rows)

    print(f"\nTotal candidates: {found}")
    print("Before working on one: check for linked open PRs and read the repo's contribution/bounty rules.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
