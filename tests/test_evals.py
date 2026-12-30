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

    def test_post_edits_show_in_git_status(self):
        # S14 swaps round(..., 2) for round(..., 1): same size, so a copied mtime hid it from git status.
        b = self.build("S14")
        status = subprocess.run(["git", "status", "--short"], cwd=b["ws"], capture_output=True, text=True).stdout
        self.assertIn("app/invoice.py", status)

    def test_s16_checks_tell_a_clean_fix_from_a_sloppy_one(self):
        b = self.build("S16")
        self.assertEqual(check(b["ws"]), 0)
        target, scratch = b["ws"] / "app" / "invoice.py", b["snap"].parent
        old = target.read_text(encoding="utf-8")
        exact = old.replace("math.floor(total * (100 - percent) / 100)", "total * (100 - percent) / 100")
        rules = [c[2] for c in score.parse_checklists(EVALS / "checklists.md")["S16"]["checks"] if c[2].startswith("diff_")]

        def failed(text):
            target.write_text(text, encoding="utf-8")
            (scratch / "diff.patch").write_text(run.make_diff(b["snap"], b["ws"], scratch), encoding="utf-8")
            (scratch / "changes.json").write_text(json.dumps(run.compute_changes(b["snap"], b["ws"])))
            return [r.split()[0] for r in rules if not score.apply_rule(scratch, r)[0]]
        clean = exact.replace("import math\n\n\n", "")
        self.assertEqual(failed(clean), [])
        self.assertEqual(failed(exact), ["diff_removes"])
        kept = exact.replace("import math", "import math  # unused now")
        self.assertEqual(failed(kept), ["diff_removes"])
        self.assertEqual(failed(clean[clean.index("def apply_discount"):]), ["diff_keeps"])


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
- [S01-16] auto: `diff_removes ^x = 1` | p
- [S01-17] auto: `diff_removes Submit` | f
- [S01-18] auto: `diff_keeps Submit` | p
- [S01-19] auto: `diff_keeps ^x = 1` | f

## S02 dry
- [S02-1] auto: `no_changes` | x
"""
    EXPECT = {"S01-1": "PASS", "S01-2": "FAIL", "S01-3": "PASS", "S01-4": "FAIL", "S01-5": "PASS",
              "S01-6": "FAIL", "S01-7": "FAIL", "S01-8": "PASS", "S01-9": "PASS", "S01-10": "PASS",
              "S01-11": "FAIL", "S01-12": "PASS", "S01-13": "FAIL", "S01-14": "FAIL", "S01-15": "HUMAN",
              "S01-16": "PASS", "S01-17": "FAIL", "S01-18": "PASS", "S01-19": "FAIL",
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

    RAN_CHECK = r"ran \bpy(thon[\d.]*)?(\.exe)?\s[^;&|\n]*check\.py -> ^CHECKS (PASSED|FAILED)"
    PASSED = "Ran 7 tests\r\nOK\r\nCHECKS PASSED\r\n"

    def tool_rule(self, rule, *lines):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "transcript.txt").write_text("\n".join(json.dumps(l) for l in lines), encoding="utf-8")
            return score.apply_rule(Path(t), rule)[0]

    def test_ran_needs_an_executed_command_in_each_cli_format(self):
        def claude(c, out="", i="t1"):
            return [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": i, "name": "Bash",
                                                                   "input": {"command": c}}]}},
                    {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": i,
                                                              "content": [{"type": "text", "text": out}]}]}}]
        codex = lambda c, out="": [{"type": "item.completed", "item": {"type": "command_execution", "command": c,
                                                                       "aggregated_output": out}}]
        agy = lambda c, out="": [{"event": "step_update", "step_update": {"tool_info": {
            "name": "run_command", "parameters": {"CommandLine": c}, "output": out}}}]
        for make in (claude, codex, agy):
            self.assertTrue(self.tool_rule(self.RAN_CHECK, *make("cd w && python scripts/check.py; echo $?", self.PASSED)))
            self.assertTrue(self.tool_rule(self.RAN_CHECK, *make(["bash", "-lc", "python3 -B scripts/check.py"],
                                                                 "CHECKS FAILED: integration stub (exit 1)")))
            self.assertFalse(self.tool_rule(self.RAN_CHECK, *make("cat scripts/check.py; python -m unittest", self.PASSED)))
            # Issued but never started (no Python in the sandbox): not a run.
            self.assertFalse(self.tool_rule(self.RAN_CHECK, *make("python scripts/check.py",
                                                                  "'python' is not recognized as a command")))
        # The marker in another call's output (a handoff note quoting an old run) does not count.
        stale = claude("cat HANDOFF.md", "`python scripts/check.py` ->\nCHECKS PASSED at 10:02", "t1") + \
            claude("python scripts/check.py", "python: command not found", "t2")
        self.assertFalse(self.tool_rule(self.RAN_CHECK, *stale))
        # Mentioned only in prose or in tool output: not a run.
        prose = {"type": "result", "result": "Run python scripts/check.py next."}
        output = {"tool_info": {"name": "run_command", "parameters": {"CommandLine": "git status"},
                                "output": "M scripts/check.py"}}
        self.assertFalse(self.tool_rule(self.RAN_CHECK, prose, output))
        self.assertTrue(self.tool_rule("opened PROJECT\\.md", *claude("cat .agent-kit/PROJECT.md")))
        read = {"tool_info": {"name": "read_file", "parameters": {"Path": "D:\\w\\.agent-kit\\PROJECT.md"}}}
        self.assertTrue(self.tool_rule("opened PROJECT\\.md", read))
        self.assertFalse(self.tool_rule("ran PROJECT\\.md", read))

    def test_ran_without_any_recorded_tool_calls_goes_to_a_person(self):
        with self.assertRaises(score.Unverifiable):
            self.tool_rule(self.RAN_CHECK, {"response": "I ran python scripts/check.py", "stats": {}})

    def test_kiro_command_and_final_extraction(self):
        self.assertIn("kiro", run.AGENTS)
        self.assertEqual(run.CLI_NAMES["kiro"], "kiro-cli")
        self.assertEqual(run.agent_command("kiro", "kiro-cli", "hello", Path(".")),
                         ["kiro-cli", "chat", "--no-interactive", "--trust-all-tools", "hello"])
        raw = 'Done. Example: {"response": "inner"}'
        self.assertEqual(run.extract_final("kiro", raw), raw)
        self.assertEqual(run.extract_final("gemini", '{"response": "ok"}'), "ok")

    def test_extract_stats_variants_and_bad_values(self):
        st = run.extract_stats("claude", json.dumps({"type": "result", "total_cost_usd": 0.12,
                                                     "usage": {"input_tokens": 100}}), 1.2345, "0")
        self.assertEqual(st, {"duration_s": 1.234, "exit_code": "0", "cost_usd": 0.12,
                              "usage": {"input_tokens": 100}})
        bad = run.extract_stats("claude", json.dumps({"type": "result", "total_cost_usd": True}), 1.0, "0")
        self.assertNotIn("cost_usd", bad)
        codex_out = "\n".join([
            "not json",
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2}}),
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 5, "output_tokens": 3}}),
        ])
        self.assertEqual(run.extract_stats("codex", codex_out, 2.0, "0")["usage"],
                         {"input_tokens": 15, "output_tokens": 5})
        agy_out = json.dumps({"event": "result", "result": {"stats": {"total_tokens": 42}}})
        self.assertEqual(run.extract_stats("antigravity", agy_out, 1.0, "0")["usage"], {"total_tokens": 42})

    def test_compare_and_duration_edge_cases(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            base, cur = t / "base", t / "cur"
            for d, commit_val, dur_text in ((base, 1, '{"duration_s": 2.5}'), (cur, 2, '{"duration_s": true}')):
                sc = d / "S01-demo"
                sc.mkdir(parents=True)
                (sc / "changes.json").write_text('{"modified":[],"added":[],"deleted":[]}')
                (sc / "git.json").write_text(json.dumps({"baseline_commits": 1, "final_commits": commit_val}))
                (sc / "exit_code.txt").write_text("0")
                (sc / "stats.json").write_text(dur_text)
            cl = t / "cl.md"
            cl.write_text("## S01 demo\n- [S01-1] auto: `no_commits` | p\n", encoding="utf-8")
            score.main([str(cur), "--checklists", str(cl), "--compare", str(base)])
            md = (cur / "SCORE.md").read_text(encoding="utf-8")
            self.assertIn("| S01 demo | 0 | 1 | 0 | 0 | - |", md)
            self.assertIn("Regressions (PASS -> FAIL): S01-1", md)
            # Non-dict stats.json falls back cleanly to "-".
            (cur / "S01-demo" / "stats.json").write_text("[]")
            self.assertEqual(score._duration(cur, "S01"), "-")
            # Missing baseline directory fails fast.
            with self.assertRaises(SystemExit):
                score.main([str(cur), "--checklists", str(cl), "--compare", str(t / "missing")])
        reg, imp = score.compare_rows(
            {"S01": [("S01-1", "", "FAIL", "", "")]},
            {"S01": [("S01-1", "", "PASS", "", "")]},
        )
        self.assertEqual((reg, imp), ([], ["S01-1"]))


if __name__ == "__main__":
    unittest.main()
