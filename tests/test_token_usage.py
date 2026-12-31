"""Tests for skills/token-usage/token-usage.py.

Each test runs the script as a subprocess with HOME pointed at a throwaway
directory, so the real ~/.claude is never read or written.

    python3 -m unittest tests/test_token_usage.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
SCRIPT = REPO_DIR / "skills" / "token-usage" / "token-usage.py"


def assistant(msg_id=None, **usage):
    message = {"role": "assistant", "usage": usage}
    if msg_id is not None:
        message["id"] = msg_id
    return {
        "type": "assistant",
        "sessionId": "s1",
        "timestamp": "2026-01-01T00:00:00Z",
        "message": message,
    }


def user(text):
    return {
        "type": "user",
        "sessionId": "s1",
        "timestamp": "2026-01-01T00:00:00Z",
        "message": {"role": "user", "content": text},
    }


def write_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for record in records:
            f.write(json.dumps(record) + "\n")


class TokenUsageTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name) / "home"
        self.project = self.home / ".claude" / "projects" / "-Users-tester-demo"
        self.project.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def run_report(self):
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("SINCE_DAYS", "SINCE_DATE")
        }
        env["HOME"] = str(self.home)
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            env=env,
            cwd=self._tmp.name,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = self.home / ".claude" / "usage" / "token_report.md"
        return report.read_text()

    def grand_total(self, report):
        m = re.search(r"\*\*Total tokens\*\*: ([\d,]+)", report)
        self.assertIsNotNone(m, report)
        return int(m.group(1).replace(",", ""))

    def grand_field(self, report, label):
        m = re.search(rf"  - {label}: ([\d,]+)", report)
        self.assertIsNotNone(m, report)
        return int(m.group(1).replace(",", ""))

    def subagent_line(self, report):
        m = re.search(r"\*\*Subagent sessions\*\*: (.+)", report)
        self.assertIsNotNone(m, report)
        return m.group(1).strip()

    def test_reported_case_dedupes_message_and_parses_subagent_once(self):
        # A 12-line session: two lines for message m1 (one per content
        # block, same usage) and ten user lines, plus ONE subagent file
        # worth 1,000 tokens.
        records = [assistant("m1", input_tokens=100)] * 2
        records += [user(f"prompt {i}") for i in range(10)]
        self.assertEqual(len(records), 12)
        write_jsonl(self.project / "s1.jsonl", records)
        write_jsonl(
            self.project / "s1" / "subagents" / "agent-a.jsonl",
            [assistant("sub-m1", input_tokens=1000)],
        )

        report = self.run_report()

        self.assertEqual(self.grand_total(report), 100)
        self.assertEqual(self.subagent_line(report), "1 (1,000 tokens)")
        self.assertIn("- **Subagents in session**: 1", report)
        self.assertEqual(report.count("`agent-a.jsonl`"), 1)

    def test_duplicate_message_id_counted_once(self):
        write_jsonl(
            self.project / "s1.jsonl",
            [assistant("m1", input_tokens=100), assistant("m1", input_tokens=100)],
        )
        self.assertEqual(self.grand_total(self.run_report()), 100)

    def test_differing_usage_keeps_largest_value_per_field(self):
        write_jsonl(
            self.project / "s1.jsonl",
            [
                assistant(
                    "m1",
                    input_tokens=100,
                    cache_read_input_tokens=50,
                    output_tokens=5,
                ),
                assistant(
                    "m1",
                    input_tokens=90,
                    cache_read_input_tokens=50,
                    output_tokens=40,
                ),
            ],
        )
        report = self.run_report()
        self.assertEqual(self.grand_field(report, "Input"), 100)
        self.assertEqual(self.grand_field(report, "Cache read"), 50)
        self.assertEqual(self.grand_field(report, "Output"), 40)
        self.assertEqual(self.grand_total(report), 190)

    def test_distinct_message_ids_are_summed(self):
        write_jsonl(
            self.project / "s1.jsonl",
            [
                assistant("m1", input_tokens=100),
                assistant("m1", input_tokens=100),
                assistant("m2", input_tokens=30, output_tokens=7),
            ],
        )
        self.assertEqual(self.grand_total(self.run_report()), 137)

    def test_lines_without_id_still_count(self):
        write_jsonl(
            self.project / "s1.jsonl",
            [
                assistant(input_tokens=10),
                assistant(input_tokens=10),
                assistant("m1", input_tokens=100),
            ],
        )
        self.assertEqual(self.grand_total(self.run_report()), 120)

    def test_message_ids_dedupe_within_a_file_only(self):
        # The same id in the main session and in a subagent file is counted
        # once in each file.
        write_jsonl(
            self.project / "s1.jsonl",
            [assistant("m1", input_tokens=100)] * 3,
        )
        write_jsonl(
            self.project / "s1" / "subagents" / "agent-a.jsonl",
            [assistant("m1", output_tokens=20)] * 3,
        )
        report = self.run_report()
        self.assertEqual(self.grand_total(report), 100)
        self.assertEqual(self.subagent_line(report), "1 (20 tokens)")

    def test_each_subagent_file_parsed_once(self):
        records = [assistant("m1", input_tokens=1)] + [
            user(f"prompt {i}") for i in range(7)
        ]
        write_jsonl(self.project / "s1.jsonl", records)
        for name, tokens in (("agent-a", 200), ("agent-b", 300)):
            write_jsonl(
                self.project / "s1" / "subagents" / f"{name}.jsonl",
                [assistant(f"{name}-m", input_tokens=tokens)] * 2,
            )
        report = self.run_report()
        self.assertEqual(self.subagent_line(report), "2 (500 tokens)")
        self.assertIn("- **Subagents in session**: 2", report)


if __name__ == "__main__":
    unittest.main()
