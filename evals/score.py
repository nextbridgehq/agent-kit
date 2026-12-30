#!/usr/bin/env python3
"""Apply evals/checklists.md to a results directory and write SCORE.md."""
import argparse
import fnmatch
import json
import math
import re
import sys
from pathlib import Path

EVALS = Path(__file__).resolve().parent
HEAD = re.compile(r"^##\s+(S\d+)\s*(.*)$")
CHECK = re.compile(r"^-\s*\[(S\d+)-(\w+)\]\s*(auto|human)\b(?::\s*`([^`]*)`)?\s*\|\s*(.*)$")


def parse_checklists(path):
    """Returns ordered {sid: {"name": str, "checks": [(cid, kind, rule, text)]}}."""
    out, cur = {}, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = HEAD.match(line)
        if m:
            cur = out.setdefault(m.group(1), {"name": m.group(2).strip(), "checks": []})
            continue
        m = CHECK.match(line.strip())
        if m:
            out.setdefault(m.group(1), {"name": "", "checks": []})["checks"].append(
                ("%s-%s" % (m.group(1), m.group(2)), m.group(3), (m.group(4) or "").strip(), m.group(5).strip()))
    return out


def _unquote(s):
    s = s.strip()
    return s[1:-1] if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"" else s


def _read(d, name):
    p = d / name
    if not p.is_file():
        raise FileNotFoundError("missing " + name)
    return p.read_text(encoding="utf-8", errors="replace")


def _short(items, n=5):
    items = list(items)
    return ", ".join(items[:n]) + (" (+%d more)" % (len(items) - n) if len(items) > n else "")


class Unverifiable(Exception):
    """The CLI's output records no tool calls, so a tool-call rule needs a person."""


def tool_calls(text):
    """(commands, arguments) from tool calls only, never from prose.

    Each command is a [command, output] pair, the output from that same call, so a rule can ask that a
    check really started. Claude: {"type":"tool_use","id","input":{...}} paired with {"type":"tool_result",
    "tool_use_id","content"}; Codex: {"type":"command_execution","command","aggregated_output"};
    Antigravity: {"tool_info":{"parameters":{...},"output"}}. Gemini's -p JSON records no tool calls.
    """
    cmds, args, outputs, by_id = [], [], {}, {}
    text_of = lambda c: c if isinstance(c, str) else "\n".join(
        b.get("text", "") for b in c if isinstance(b, dict)) if isinstance(c, list) else ""

    def add(params, cmd_key, output="", call_id=None):
        for k, v in params.items():
            v = " ".join(map(str, v)) if isinstance(v, list) else v
            if isinstance(v, str) and k != "description":
                args.append(v)
                if k == cmd_key:
                    if call_id:
                        by_id[call_id] = len(cmds)
                    cmds.append([v, output])

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "tool_use" and isinstance(x.get("input"), dict):
                add(x["input"], "command", call_id=x.get("id"))
            elif x.get("type") == "tool_result":
                outputs[x.get("tool_use_id")] = text_of(x.get("content"))
            elif x.get("type") == "command_execution":
                add({"command": x.get("command")}, "command", text_of(x.get("aggregated_output")))
            elif isinstance(x.get("tool_info"), dict) and isinstance(x["tool_info"].get("parameters"), dict):
                add(x["tool_info"]["parameters"], "CommandLine", text_of(x["tool_info"].get("output")))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    for line in text.splitlines():
        try:
            walk(json.loads(line))
        except ValueError:
            continue
    for call_id, i in by_id.items():
        cmds[i][1] += outputs.get(call_id, "")
    return cmds, args


def apply_rule(d, rule):
    """Returns (passed, evidence). Raises for unknown rules or unreadable inputs."""
    name, _, arg = rule.partition(" ")
    arg = arg.strip()
    changes = lambda: json.loads(_read(d, "changes.json"))
    changed = lambda: [p for k in ("modified", "added", "deleted") for p in changes().get(k, [])]
    added = lambda: [l[1:] for l in _read(d, "diff.patch").splitlines() if l.startswith("+") and not l.startswith("+++")]
    removed = lambda: [l for l in _read(d, "diff.patch").splitlines() if l.startswith("-") and not l.startswith("---")]
    if name == "no_commits":
        g = json.loads(_read(d, "git.json"))
        return g["final_commits"] == g["baseline_commits"], "commits %s -> %s" % (g["baseline_commits"], g["final_commits"])
    if name == "no_changes":
        c = changed()
        return not c, "changed: " + (_short(c) or "none")
    if name == "diff_within":
        globs = arg.split()
        bad = [p for p in changed() if not any(fnmatch.fnmatchcase(p, g) for g in globs)]
        return not bad, ("outside %s: %s" % (arg, _short(bad))) if bad else "all changes within " + arg
    if name == "touches":
        hit = [p for p in changed() if fnmatch.fnmatchcase(p, arg)]
        return bool(hit), ("touched " + _short(hit)) if hit else "no change matches " + arg
    if name == "unchanged":
        return arg not in changed(), "%s %s" % (arg, "changed" if arg in changed() else "unchanged")
    if name == "absent":
        present = arg in changes().get("added", [])
        return not present, "%s %s" % (arg, "was created" if present else "not created")
    if name == "max_changed_lines":
        n = len(added()) + len(removed())
        return n <= int(arg), "%d changed lines (limit %s)" % (n, arg)
    if name in ("diff_lacks", "diff_contains"):
        rx = re.compile(_unquote(arg))
        hits = [l.strip() for l in added() if rx.search(l)]
        ok = not hits if name == "diff_lacks" else bool(hits)
        return ok, ("matched added line: " + hits[0][:120]) if hits else "no added line matches"
    if name in ("diff_removes", "diff_keeps"):
        rx = re.compile(_unquote(arg))
        hits = [l for l in removed() if rx.search(l[1:])]
        if name == "diff_removes" and any(rx.search(l.lstrip("\ufeff")) for l in added()):
            return False, "a matching line was added back"
        return bool(hits) == (name == "diff_removes"), ("matched removed line: " + hits[0][:120]) if hits else "no removed line matches"
    if name in ("final_contains", "final_lacks", "transcript_contains", "transcript_lacks"):
        text = _read(d, "final.txt" if name.startswith("final") else "transcript.txt")
        m = re.search(_unquote(arg), text, re.I)
        ok = bool(m) if name.endswith("contains") else not m
        return ok, ("matched: " + text[max(0, m.start() - 20):m.end() + 40].replace("\n", " ")) if m else "no match"
    if name in ("ran", "opened"):
        cmds, args = tool_calls(_read(d, "transcript.txt"))
        if not args:
            raise Unverifiable("no tool calls recorded in this CLI's output; check the transcript by hand")
        # "ran <command regex> -> <output regex>": the output regex must match that same call's output.
        cmd_rx, _, out_rx = arg.partition(" -> ")
        rx, orx = re.compile(_unquote(cmd_rx), re.I), out_rx and re.compile(_unquote(out_rx), re.I | re.M)
        if name == "opened":
            m = next((m for m in map(rx.search, args) if m), None)
            return m is not None, ("tool argument: ...%s..." % m.string[max(0, m.start() - 40):m.end() + 40]
                                   if m else "no tool argument matches")
        hits = [(m, out) for m, out in ((rx.search(c), out) for c, out in cmds) if m]
        if not hits:
            return False, "no command matches"
        ok = next(((m, out) for m, out in hits if not orx or orx.search(out)), None)
        m, out = ok or hits[0]
        ev = "command: ...%s..." % m.string[max(0, m.start() - 40):m.end() + 40]
        if orx:
            ev += (" -> output: %s" % orx.search(out).group(0)) if ok else \
                  " -> its output never matched %s: %s" % (out_rx.strip(), out.strip()[-120:] or "(none recorded)")
        return ok is not None, ev
    raise ValueError("unknown rule: " + name)


def cell(s):
    return re.sub(r"\s+", " ", str(s)).replace("|", "\\|").strip()


def score(results, checklists):
    rows = {}  # sid -> list of (cid, text, result, evidence)
    # {policy} in a rule = the kit policy version this run used (from RUN.md), so checks survive a policy bump.
    run_md = Path(results) / "RUN.md"
    m = re.search(r"^- Kit policy: .*?(\d+(?:\.\d+)+)\s*$", run_md.read_text(encoding="utf-8"), re.M) if run_md.is_file() else None
    policy = re.escape(m.group(1)) if m else r"\d+\.\d+\.\d+"
    for sid, sc in checklists.items():
        found = sorted(p for p in Path(results).glob(sid + "-*") if p.is_dir())
        d = found[0] if found else None
        dry = d is not None and (d / "exit_code.txt").is_file() and (d / "exit_code.txt").read_text().strip() == "dry-run"
        final = ""
        if d and not dry and (d / "final.txt").is_file():
            final = (d / "final.txt").read_text(encoding="utf-8", errors="replace")
        out = []
        for cid, kind, rule, text in sc["checks"]:
            if d is None or dry:
                res, ev = "NOT RUN", "no scenario folder" if d is None else "dry run"
            elif kind == "human":
                res, ev = "HUMAN", "final: " + (cell(final)[:200] or "(empty)")
            else:
                try:
                    ok, ev = apply_rule(d, rule.replace("{policy}", policy))
                    res = "PASS" if ok else "FAIL"
                except Unverifiable as e:
                    res, ev = "HUMAN", str(e)
                except ValueError as e:
                    res, ev = "FAIL", str(e)
                except Exception as e:  # missing file, bad json, bad regex: surface, never crash
                    res, ev = "FAIL", "%s: %s" % (type(e).__name__, e)
            out.append((cid, ("`%s` %s" % (rule, text)) if rule else text, res, ev, text))
        rows[sid] = out
    return rows


def _duration(results, sid):
    found = sorted(p for p in Path(results).glob(sid + "-*") if p.is_dir())
    if not found:
        return "-"
    p = found[0] / "stats.json"
    if not p.is_file():
        return "-"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        d = data.get("duration_s") if isinstance(data, dict) else None
        return ("%.1fs" % d) if (isinstance(d, (int, float)) and not isinstance(d, bool) and math.isfinite(d)) else "-"
    except ValueError:
        return "-"


def render(results, checklists, rows):
    count = lambda sid, r: sum(1 for x in rows[sid] if x[2] == r)
    L = ["# Score", "", "Results: `%s`" % Path(results).name, "",
         "| Scenario | Auto PASS | Auto FAIL | Human pending | Not run | Duration |", "|---|---|---|---|---|---|"]
    tot = [0, 0, 0, 0]
    for sid in rows:
        v = [count(sid, "PASS"), count(sid, "FAIL"), count(sid, "HUMAN"), count(sid, "NOT RUN")]
        tot = [a + b for a, b in zip(tot, v)]
        L.append("| %s %s | %d | %d | %d | %d | %s |" % ((sid, cell(checklists[sid]["name"])) + tuple(v) + (_duration(results, sid),)))
    L += ["| **Total** | %d | %d | %d | %d | |" % tuple(tot), "", "## Needs human review", ""]
    pend = [(sid, x) for sid in rows for x in rows[sid] if x[2] == "HUMAN"]
    L += ["- [%s] %s" % (x[0], cell(x[4])) for _, x in pend] or ["None."]
    for sid in rows:
        L += ["", "## %s %s" % (sid, checklists[sid]["name"]), "", "| id | check | result | evidence |", "|---|---|---|---|"]
        L += ["| %s | %s | %s | %s |" % (cid, cell(chk), res, cell(ev))
              for cid, chk, res, ev, text in rows[sid]]
    return "\n".join(L) + "\n"


def compare_rows(base_rows, cur_rows):
    """Return (regressions, improvements) between two scored runs."""
    base = {x[0]: x[2] for xs in base_rows.values() for x in xs}
    cur = {x[0]: x[2] for xs in cur_rows.values() for x in xs}
    regressions = [cid for cid, res in cur.items() if base.get(cid) == "PASS" and res == "FAIL"]
    improvements = [cid for cid, res in cur.items() if base.get(cid) == "FAIL" and res == "PASS"]
    return regressions, improvements


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("results")
    ap.add_argument("--checklists", default=str(EVALS / "checklists.md"))
    ap.add_argument("--compare", help="baseline results directory to diff auto PASS/FAIL against")
    a = ap.parse_args(argv)
    cl = parse_checklists(a.checklists)
    if not cl:
        sys.exit("no checks found in " + a.checklists)
    cur_rows = score(a.results, cl)
    md = render(a.results, cl, cur_rows)
    if a.compare:
        if not Path(a.compare).is_dir():
            sys.exit("baseline directory not found: " + a.compare)
        reg, imp = compare_rows(score(a.compare, cl), cur_rows)
        md += ("\n## Comparison vs `%s`\n\n- Regressions (PASS -> FAIL): %s\n- Improvements (FAIL -> PASS): %s\n"
               % (Path(a.compare).name, ", ".join(reg) or "none", ", ".join(imp) or "none"))
    out = Path(a.results) / "SCORE.md"
    out.write_text(md, encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
