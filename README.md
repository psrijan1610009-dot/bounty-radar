# Bounty Radar

**CLI tool to discover fresh, low-competition paid GitHub bounty issues**

`bounty_radar.py` queries the GitHub Search API using only the Python standard library, targets sources with verified payout histories, and filters out spam/honeypot organizations.

## Tracked Sources

- **Algora (`algora-pbc[bot]`)** — Filtered to unassigned, low-comment open issues.
- **Expensify (`Expensify/App`, `Help Wanted`)** — Proposal-based \$250 bounties (shown regardless of internal reviewer assignment).
- **tscircuit (`org:tscircuit`, `💎 Bounty`)** — Filtered to unassigned, low-comment open issues.

Includes a built-in blocklist of known unescrowed/spam bounty orgs.

## Usage

```bash
# Defaults: issues created in the last 14 days, <= 8 comments
python bounty_radar.py

# Custom window & competition filter
python bounty_radar.py --days 7 --max-comments 5
```

### Higher Rate Limit (Optional)

Set `GITHUB_TOKEN` (for example, from `gh auth token`) to raise the GitHub Search API rate limit from 10 to 30 requests/minute:

```powershell
$env:GITHUB_TOKEN = gh auth token
python bounty_radar.py --days 14 --max-comments 8
```

## Requirements

- Python 3.10+ (zero external packages)

## License

MIT
