# bounty-radar

A small Python script I wrote to find open GitHub bounty issues without digging through spammy repos.

It uses only the Python standard library and searches the GitHub Issues API across three sources that have a track record of actually paying:
- **Algora** (`commenter:algora-pbc[bot]`)
- **Expensify** (`repo:Expensify/App`, `Help Wanted` label — proposal-based)
- **tscircuit** (`org:tscircuit`, bounty label)

A small hardcoded blocklist skips orgs I've seen posting unescrowed or spammy bounty issues.

## Usage

```bash
# Last 14 days, up to 8 comments (default)
python bounty_radar.py

# Tighter filter on a single source
python bounty_radar.py --days 7 --max-comments 5 --source algora

# Extra org to ignore and JSON output for scripting
python bounty_radar.py --exclude-owner some-org --json
```

If you hit GitHub's unauthenticated search rate limit (10 req/min), set `GITHUB_TOKEN`:

```powershell
$env:GITHUB_TOKEN = gh auth token
python bounty_radar.py
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Known limitations

- Only checks the first 30 results per source (no pagination yet).
- Does not detect linked open PRs automatically — check an issue before starting work.
- Requires Python 3.10+.

## License

MIT
