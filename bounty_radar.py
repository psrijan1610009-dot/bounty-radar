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
    "Tenstorrent (AI/hardware)": ("org:tenstorrent label:bounty", False),
}

# Orgs seen posting fake/unescrowed "bounties" or AI-bait issues.
BLOCKLIST = {
    "securebananalabs",
    "unsafelabs",
    "alfrexo95",
    "zhangjiayang6835-cyber",
    "relayhop",
}


def build_query(
    src: str,
    strict: bool,
    since: str,
    max_comments: int,
    blocklist: set[str] | None = None,
) -> str:
    query = f"{src} is:issue is:open is:unlocked created:>={since}"
    if strict:
        query += f" no:assignee comments:<={max_comments}"
    for owner in sorted({o.lower() for o in (blocklist or set()) if o.strip()}):
        query += f" -org:{owner}"
    return query


def extract_owner(repository_url: str) -> str:
    parts = repository_url.rstrip("/").split("/")
    if len(parts) < 2:
        return ""
    return parts[-2].lower()


def is_rewarded_or_locked(item: dict) -> bool:
    if item.get("locked", False):
        return True
    for label in item.get("labels", []):
        name = label.get("name", "").lower()
        if "rewarded" in name or name == "paid":
            return True
    return False


def filter_items(items: list[dict], blocklist: set[str]) -> list[dict]:
    normalized = {owner.lower() for owner in blocklist}
    return [
        it for it in items
        if extract_owner(it.get("repository_url", "")) not in normalized
        and not is_rewarded_or_locked(it)
    ]


def select_sources(filters: list[str] | None) -> dict[str, tuple[str, bool]]:
    if not filters:
        return dict(SOURCES)
    needles = [f.lower() for f in filters]
    return {
        name: cfg
        for name, cfg in SOURCES.items()
        if any(needle in name.lower() for needle in needles)
    }


def format_issue_record(source: str, item: dict) -> dict:
    return {
        "source": source,
        "title": item["title"],
        "url": item["html_url"],
        "owner": extract_owner(item.get("repository_url", "")),
        "comments": item["comments"],
        "created_at": item["created_at"][:10],
        "labels": [label["name"] for label in item.get("labels", [])],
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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=14, help="only issues created in the last N days")
    ap.add_argument("--max-comments", type=int, default=8, help="skip crowded issues")
    ap.add_argument(
        "--source",
        action="append",
        help="only query sources matching this substring (case-insensitive, repeatable)",
    )
    ap.add_argument(
        "--exclude-owner",
        action="append",
        default=[],
        help="extra GitHub owner/org to ignore (case-insensitive, repeatable)",
    )
    ap.add_argument("--json", action="store_true", help="print results as JSON")
    args = ap.parse_args(argv)
    if args.days < 1:
        ap.error("--days must be at least 1")
    if args.max_comments < 0:
        ap.error("--max-comments cannot be negative")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    selected = select_sources(args.source)
    if not selected:
        available = ", ".join(SOURCES)
        print(f"No sources matched {args.source}. Available: {available}", file=sys.stderr)
        return 2

    token = os.environ.get("GITHUB_TOKEN")
    since = (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=args.days)).isoformat()
    blocklist = BLOCKLIST | {owner.lower() for owner in args.exclude_owner}
    found = 0
    json_results: list[dict] = []

    for name, (src, strict) in selected.items():
        query = build_query(src, strict, since, args.max_comments, blocklist)
        try:
            items = search(query, token)
        except Exception as exc:  # network / rate-limit errors
            print(f"\n[{name}] error: {exc}", file=sys.stderr)
            continue

        rows = filter_items(items, blocklist)
        if args.json:
            json_results.extend(format_issue_record(name, it) for it in rows)
        else:
            mode = "" if strict else " [comment/assignee filter skipped]"
            print(f"\n=== {name} ({len(rows)}){mode} ===")
            for it in rows:
                labels = ", ".join(l["name"] for l in it.get("labels", []))
                print(f"- [{it['comments']} comments | {it['created_at'][:10]}] {it['title']}")
                print(f"  {it['html_url']}" + (f"\n  labels: {labels}" if labels else ""))
        found += len(rows)

    if args.json:
        print(json.dumps(json_results, indent=2))
    else:
        print(f"\nTotal candidates: {found}")
        print("Before working on one: check for linked open PRs and read the repo's contribution/bounty rules.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
