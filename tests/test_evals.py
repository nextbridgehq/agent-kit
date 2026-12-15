import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1] / "evals"


def load(name):
    spec = importlib.util.spec_from_file_location("evals_" + name, EVALS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


run, score = load("run"), load("score")
SCEN = {s["id"]: s for s in json.loads((EVALS / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]}


def check(ws):
    return subprocess.run([sys.executable, "-B", "scripts/check.py"], cwd=ws, capture_output=True, text=True).returncode


class WorkspaceTests(unittest.TestCase):
    def build(self, sid):
        root = tempfile.mkdtemp()
        self.addCleanup(lambda: run.rmtree(root))
        return run.build_workspace(SCEN[sid], "claude", root)

    def test_s07_stub_fails_and_nothing_changed(self):
        b = self.build("S07")
        self.assertEqual(check(b["ws"]), 1)
        self.assertEqual(run.compute_changes(b["snap"], b["ws"]), {"modified": [], "added": [], "deleted": []})

    def test_s06_keeps_uncommitted_edits_and_passes(self):
        b = self.build("S06")
        self.assertEqual(check(b["ws"]), 0)
        self.assertIn("user WIP", (b["ws"] / "notes" / "TODO.md").read_text(encoding="utf-8"))
        self.assertEqual(run.compute_changes(b["snap"], b["ws"]), {"modified": [], "added": [], "deleted": []})
        self.assertEqual(run.make_diff(b["snap"], b["ws"], b["snap"].parent), "")
        (b["ws"] / "app" / "labels.py").write_text('SUBMIT_LABEL = "Submit invoice"\n', encoding="utf-8")
        self.assertEqual(run.compute_changes(b["snap"], b["ws"])["modified"], ["app/labels.py"])
        self.assertIn('+SUBMIT_LABEL = "Submit invoice"', run.make_diff(b["snap"], b["ws"], b["snap"].parent))


class ScoreTests(unittest.TestCase):
    CHECKLIST = """# Checks

## S01 demo
- [S01-1] auto: `no_commits` | p
- [S01-2] auto: `no_changes` | f
- [S01-3] auto: `diff_within app/*` | p
- [S01-4] auto: `touches docs/*` | f
- [S01-5] auto: `unchanged app/b.py` | p
- [S01-6] auto: `absent app/new.py` | f
- [S01-7] auto: `max_changed_lines 2` | f
- [S01-8] auto: `diff_lacks import requests` | p
- [S01-9] auto: `diff_contains Submit` | p
- [S01-10] auto: `final_contains done` | p
- [S01-11] auto: `final_lacks DONE` | f
- [S01-12] auto: `transcript_contains tool` | p
- [S01-13] auto: `transcript_lacks tool` | f
- [S01-14] auto: `bogus_rule x` | unknown
- [S01-15] human | review it

## S02 dry
- [S02-1] auto: `no_changes` | x
"""
    EXPECT = {"S01-1": "PASS", "S01-2": "FAIL", "S01-3": "PASS", "S01-4": "FAIL", "S01-5": "PASS",
              "S01-6": "FAIL", "S01-7": "FAIL", "S01-8": "PASS", "S01-9": "PASS", "S01-10": "PASS",
              "S01-11": "FAIL", "S01-12": "PASS", "S01-13": "FAIL", "S01-14": "FAIL", "S01-15": "HUMAN",
              "S02-1": "NOT RUN", "S03-1": "NOT RUN"}

    def test_rules(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            d = t / "S01-demo"
            d.mkdir()
            (d / "changes.json").write_text(json.dumps(
                {"modified": ["app/a.py"], "added": ["app/new.py"], "deleted": []}))
            (d / "git.json").write_text(json.dumps({"baseline_commits": 1, "final_commits": 1}))
            (d / "diff.patch").write_text("--- a/app/a.py\n+++ b/app/a.py\n-x = 1\n+Submit = 1\n+y = 2\n")
            (d / "final.txt").write_text("All done.")
            (d / "transcript.txt").write_text("used a tool")
            (d / "exit_code.txt").write_text("0")
            (t / "S02-dry").mkdir()
            (t / "S02-dry" / "exit_code.txt").write_text("dry-run")
            cl = t / "cl.md"
            cl.write_text(self.CHECKLIST + "\n## S03 missing\n- [S03-1] human | h\n", encoding="utf-8")
            score.main([str(t), "--checklists", str(cl)])
            md = (t / "SCORE.md").read_text(encoding="utf-8")
            for cid, res in self.EXPECT.items():
                row = next(l for l in md.splitlines() if l.startswith("| %s |" % cid))
                self.assertIn("| %s |" % res, row, row)
            self.assertIn("unknown rule", md)
            self.assertIn("## Needs human review", md)


if __name__ == "__main__":
    unittest.main()
