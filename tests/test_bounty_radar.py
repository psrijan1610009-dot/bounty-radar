import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import bounty_radar


SAMPLE_ITEMS = [
    {
        "title": "Fix CLI flag parsing",
        "html_url": "https://github.com/acme/tool/issues/42",
        "repository_url": "https://api.github.com/repos/Acme/tool",
        "comments": 2,
        "created_at": "2026-12-20T10:00:00Z",
        "labels": [{"name": "bug"}, {"name": "bounty"}],
    },
    {
        "title": "Suspicious fake bounty",
        "html_url": "https://github.com/unsafelabs/scam/issues/1",
        "repository_url": "https://api.github.com/repos/UnsafeLabs/scam",
        "comments": 0,
        "created_at": "2026-12-21T10:00:00Z",
        "labels": [],
    },
]


class TestBountyRadarHelpers(unittest.TestCase):
    def test_build_query_strict(self):
        q = bounty_radar.build_query("commenter:algora-pbc[bot]", True, "2026-12-15", 5, {"UnsafeLabs"})
        self.assertEqual(
            q,
            "commenter:algora-pbc[bot] is:issue is:open is:unlocked created:>=2026-12-15 no:assignee comments:<=5 -org:unsafelabs",
        )

    def test_build_query_non_strict(self):
        q = bounty_radar.build_query('repo:Expensify/App label:"Help Wanted"', False, "2026-12-15", 5)
        self.assertEqual(
            q,
            'repo:Expensify/App label:"Help Wanted" is:issue is:open is:unlocked created:>=2026-12-15',
        )

    def test_extract_owner(self):
        self.assertEqual(bounty_radar.extract_owner("https://api.github.com/repos/Expensify/App"), "expensify")
        self.assertEqual(bounty_radar.extract_owner("https://api.github.com/repos/Foo/Bar/"), "foo")
        self.assertEqual(bounty_radar.extract_owner("invalid"), "")

    def test_filter_items_case_insensitive_blocklist_and_rewarded_or_locked(self):
        extra = [
            {
                "title": "Locked issue",
                "html_url": "https://github.com/acme/tool/issues/99",
                "repository_url": "https://api.github.com/repos/acme/tool",
                "comments": 0,
                "created_at": "2026-12-22T10:00:00Z",
                "locked": True,
                "labels": [],
            },
            {
                "title": "Already rewarded",
                "html_url": "https://github.com/acme/tool/issues/100",
                "repository_url": "https://api.github.com/repos/acme/tool",
                "comments": 1,
                "created_at": "2026-12-22T10:00:00Z",
                "locked": False,
                "labels": [{"name": "💰 Rewarded"}],
            },
        ]
        filtered = bounty_radar.filter_items(SAMPLE_ITEMS + extra, {"unsafelabs"})
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["title"], "Fix CLI flag parsing")

    def test_select_sources(self):
        all_sources = bounty_radar.select_sources(None)
        self.assertEqual(set(all_sources.keys()), set(bounty_radar.SOURCES.keys()))

        subset = bounty_radar.select_sources(["algora", "tscircuit"])
        self.assertEqual(len(subset), 2)
        self.assertIn("Algora (verified bot)", subset)
        self.assertIn("tscircuit", subset)

        self.assertEqual(bounty_radar.select_sources(["does-not-exist"]), {})

    def test_format_issue_record(self):
        rec = bounty_radar.format_issue_record("Algora", SAMPLE_ITEMS[0])
        self.assertEqual(rec["source"], "Algora")
        self.assertEqual(rec["owner"], "acme")
        self.assertEqual(rec["created_at"], "2026-12-20")
        self.assertEqual(rec["labels"], ["bug", "bounty"])


class TestBountyRadarCLI(unittest.TestCase):
    def test_parse_args_rejects_invalid_values(self):
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                bounty_radar.parse_args(["--days", "0"])
            with self.assertRaises(SystemExit):
                bounty_radar.parse_args(["--max-comments", "-1"])

    def test_main_unknown_source_returns_2(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = bounty_radar.main(["--source", "nonexistent"])
        self.assertEqual(code, 2)
        self.assertIn("No sources matched", stderr.getvalue())

    def test_main_json_output_and_exclude_owner(self):
        stdout = io.StringIO()
        with patch.object(bounty_radar, "search", return_value=SAMPLE_ITEMS):
            with redirect_stdout(stdout):
                code = bounty_radar.main(["--source", "algora", "--json"])
        self.assertEqual(code, 0)
        parsed = json.loads(stdout.getvalue())
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["owner"], "acme")

        stdout2 = io.StringIO()
        with patch.object(bounty_radar, "search", return_value=SAMPLE_ITEMS):
            with redirect_stdout(stdout2):
                code2 = bounty_radar.main(["--source", "algora", "--exclude-owner", "acme", "--json"])
        self.assertEqual(code2, 0)
        self.assertEqual(json.loads(stdout2.getvalue()), [])

    def test_main_handles_network_error_gracefully(self):
        stderr = io.StringIO()
        stdout = io.StringIO()
        with patch.object(bounty_radar, "search", side_effect=RuntimeError("rate limit")):
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = bounty_radar.main(["--source", "algora"])
        self.assertEqual(code, 0)
        self.assertIn("rate limit", stderr.getvalue())
        self.assertIn("Total candidates: 0", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
