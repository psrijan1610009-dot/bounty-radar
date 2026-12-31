# bounty-radar

A small Python script I wrote to find open GitHub bounty issues without digging through spammy repos.

It uses only the Python standard library and searches the GitHub Issues API across four sources that have a track record of actually paying:
- **Algora** (`commenter:algora-pbc[bot]`)
- **Expensify** (`repo:Expensify/App`, `Help Wanted` label — proposal-based)
- **tscircuit** (`org:tscircuit`, bounty label)
- **Tenstorrent** (`org:tenstorrent`, `bounty` label — AI/hardware)

A small blocklist is passed directly to GitHub (`-org:`) to skip orgs seen posting unescrowed or spammy bounty issues, along with `is:unlocked` and UTC date cutoffs. Issues labeled `Rewarded` or `paid` are also filtered out.

## CLI Usage

```bash
# Last 14 days, up to 8 comments (default)
python bounty_radar.py

# Tighter filter on a single source
python bounty_radar.py --days 7 --max-comments 5 --source algora

# Extra org to ignore and JSON output for scripting
python bounty_radar.py --exclude-owner some-org --json
```

## Local Web GUI

```bash
python serve_gui.py
# Open http://127.0.0.1:8765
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
- Comment/assignee filters are skipped for proposal-based sources (`Expensify`, `Tenstorrent`).
- Does not detect linked open PRs automatically — check an issue before starting work.
- Requires Python 3.10+.

## License

MIT
