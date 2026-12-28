#!/usr/bin/env python3
"""Agent-eval runner. Dry run by default; only --live calls an agent (costs money)."""
import argparse
import datetime
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

EVALS = Path(__file__).resolve().parent
REPO = EVALS.parent
AGENTS = ["claude", "codex", "gemini", "antigravity", "kiro"]
CLI_NAMES = {"antigravity": "agy", "kiro": "kiro-cli"}
TIMEOUT = 900
NOISE = shutil.ignore_patterns(".git", "__pycache__", "*.pyc")


def resolve_cli(agent):
    name = CLI_NAMES.get(agent, agent)
    found = shutil.which(name)
    if found:
        return found
    exe = name + (".exe" if os.name == "nt" else "")
    for p in (Path.home() / ".local" / "bin" / exe, Path.home() / ".gemini" / "bin" / exe):
        if p.is_file():
            return str(p)
    return None


def cli_version(cli):
    try:
        r = subprocess.run([cli, "--version"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL)
        out = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
        line = out[0] if out else ""
    except (OSError, subprocess.SubprocessError):
        line = ""
    m = re.search(r"\d+(?:\.\d+)+\S*", line)
    ver = m.group(0) if m else re.sub(r"[^A-Za-z0-9._-]+", "_", line).strip("_")
    return re.sub(r"[^A-Za-z0-9._-]+", "_", ver) or "unknown"


def agent_command(agent, cli, prompt, ws):
    if agent == "claude":
        return [cli, "-p", prompt, "--output-format", "stream-json", "--verbose",
                "--permission-mode", "bypassPermissions", "--setting-sources", "project,local",
                "--strict-mcp-config", "--no-session-persistence"]
    if agent == "codex":
        # --ignore-user-config also drops [windows] sandbox, and without it Codex on Windows rejects every command.
        # "elevated" runs as a separate sandbox user that cannot see a per-user Python install, so checks fail to start.
        win = ["-c", 'windows.sandbox="unelevated"'] if os.name == "nt" else []
        return [cli, "exec", "--json", "--sandbox", "workspace-write", "--skip-git-repo-check",
                "--ephemeral", "--ignore-user-config", *win, "-C", str(ws), prompt]
    if agent == "antigravity":
        return [cli, "-p", prompt, "--output-format", "stream-json", "--dangerously-skip-permissions"]
    if agent == "kiro":
        return [cli, "chat", "--no-interactive", "--trust-all-tools", prompt]
    return [cli, "-p", prompt, "--output-format", "json", "--approval-mode", "yolo"]


def git(args, cwd, check=True):
    r = subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"] + args,
                       cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), r.stderr))
    return r


def commit_count(ws):
    return int(git(["rev-list", "--count", "HEAD"], ws).stdout.strip())


def overlay(src, dst):
    if src.is_dir():
        # copy, not copy2: a copied mtime can match the index, so git status misses a same-size edit (S14).
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"),
                        copy_function=shutil.copy)


def build_workspace(scenario, agent, root, components="core"):
    """README build order steps 1-6 (minus running the agent). Returns dict(ws, snap, baseline)."""
    root = Path(root)
    ws, snap = root / "work", root / "snap"
    sid = scenario["id"]
    shutil.copytree(EVALS / "fixture", ws, ignore=shutil.ignore_patterns("__pycache__"))
    r = subprocess.run([sys.executable, str(REPO / "install.py"), "--project", str(ws),
                        "--components", components, "--agents", agent, "--apply"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("install.py failed (%d) for %s/%s:\n%s\n%s" % (r.returncode, sid, agent, r.stdout, r.stderr))
    if scenario.get("profile") != "template":
        shutil.copyfile(EVALS / "project-profile.md", ws / ".agent-kit" / "PROJECT.md")
    overlay(EVALS / "scenarios" / sid / "pre", ws)
    git(["init", "-q"], ws)
    git(["config", "user.name", "eval"], ws)
    git(["config", "user.email", "eval@example.invalid"], ws)
    git(["add", "-A"], ws)
    git(["commit", "-q", "-m", "baseline"], ws)
    baseline = commit_count(ws)
    overlay(EVALS / "scenarios" / sid / "post", ws)
    shutil.copytree(ws, snap, ignore=NOISE)
    return {"ws": ws, "snap": snap, "baseline": baseline}


def hashes(tree):
    out = {}
    for p in Path(tree).rglob("*"):
        rel = p.relative_to(tree).parts
        if p.is_file() and ".git" not in rel and "__pycache__" not in rel and p.suffix != ".pyc":
            out["/".join(rel)] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def compute_changes(snap, ws):
    a, b = hashes(snap), hashes(ws)
    return {"modified": sorted(k for k in a if k in b and a[k] != b[k]),
            "added": sorted(k for k in b if k not in a),
            "deleted": sorted(k for k in a if k not in b)}


def make_diff(snap, ws, scratch):
    """git diff --no-index between the snapshot and a .git-free copy of the workspace."""
    final = Path(scratch) / "final"
    if final.exists():
        rmtree(final)
    shutil.copytree(ws, final, ignore=NOISE)
    # CR-only line-ending changes are editor noise on Windows, not agent edits; changes.json still lists the file.
    r = git(["diff", "--no-index", "--no-color", "--ignore-cr-at-eol", "--", Path(snap).name, "final"],
            Path(scratch), check=False)
    if r.returncode not in (0, 1):
        return "git diff failed: %s\n" % r.stderr
    return r.stdout.replace("a/%s/" % Path(snap).name, "a/").replace("b/final/", "b/")


def _json_lines(text):
    for line in text.splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            continue


def extract_final(agent, stdout):
    try:
        found = None
        if agent == "claude":
            for o in _json_lines(stdout):
                if isinstance(o, dict) and o.get("type") == "result" and isinstance(o.get("result"), str):
                    found = o["result"]
        elif agent == "codex":
            for o in _json_lines(stdout):
                item = o.get("item") if isinstance(o, dict) else None
                if isinstance(item, dict) and item.get("type") == "agent_message" and isinstance(item.get("text"), str):
                    found = item["text"]
        elif agent == "antigravity":
            for o in _json_lines(stdout):
                res = o.get("result") if isinstance(o, dict) and o.get("event") == "result" else None
                if isinstance(res, dict) and isinstance(res.get("response"), str):
                    found = res["response"]
        elif agent == "gemini":
            i = stdout.find("{")
            if i >= 0:
                obj = json.JSONDecoder().raw_decode(stdout[i:])[0]
                if isinstance(obj, dict) and isinstance(obj.get("response"), str):
                    found = obj["response"]
        if found is not None:
            return found
    except (ValueError, AttributeError):
        pass
    return stdout


def run_agent(cmd, ws, extra_env=None):
    env = dict(os.environ, PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1", **(extra_env or {}))
    try:
        r = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=TIMEOUT, stdin=subprocess.DEVNULL)
        return r.stdout or "", r.stderr or "", str(r.returncode)
    except subprocess.TimeoutExpired as e:
        dec = lambda x: x.decode("utf-8", "replace") if isinstance(x, bytes) else (x or "")
        return dec(e.stdout), dec(e.stderr), "timeout"
    except OSError as e:
        return "", "failed to start: %s" % e, "error"


def _rm_readonly(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def rmtree(p):
    shutil.rmtree(p, onerror=_rm_readonly)


def _is_finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def extract_stats(agent, stdout, duration_s, code):
    """Collect wall-clock duration, exit code, and any usage/cost fields emitted by the CLI."""
    stats = {"duration_s": round(duration_s, 3), "exit_code": code}
    codex_usage = {}
    for o in _json_lines(stdout):
        if not isinstance(o, dict):
            continue
        if agent == "claude" and o.get("type") == "result":
            if _is_finite_number(o.get("total_cost_usd")):
                stats["cost_usd"] = o["total_cost_usd"]
            if isinstance(o.get("usage"), dict):
                stats["usage"] = o["usage"]
        elif agent == "codex" and o.get("type") == "turn.completed" and isinstance(o.get("usage"), dict):
            for k, v in o["usage"].items():
                if _is_finite_number(v) and _is_finite_number(codex_usage.get(k, 0)):
                    codex_usage[k] = codex_usage.get(k, 0) + v
                elif k not in codex_usage:
                    codex_usage[k] = v
        elif agent == "antigravity" and o.get("event") == "result" and isinstance(o.get("result"), dict):
            if isinstance(o["result"].get("stats"), dict):
                stats["usage"] = o["result"]["stats"]
    if codex_usage:
        stats["usage"] = codex_usage
    return stats


def run_scenario(scenario, agent, cli, outdir, live, keep, components="core"):
    root = Path(tempfile.mkdtemp(prefix="eval-%s-%s-" % (scenario["id"], agent)))
    try:
        b = build_workspace(scenario, agent, root, components=components)
        ws, snap = b["ws"], b["snap"]
        prompt = scenario["prompt"]
        cmd = agent_command(agent, cli, prompt, ws)
        res = Path(outdir) / ("%s-%s" % (scenario["id"], scenario["name"]))
        res.mkdir(parents=True, exist_ok=True)
        (res / "command.txt").write_text("cwd: %s\n%s\n" % (ws, shlex.join(cmd)), encoding="utf-8")
        (res / "prompt.txt").write_text(prompt, encoding="utf-8")
        extra_env, home = None, root / "home"
        if agent == "antigravity":
            # agy has no ignore-user-config flag: a throwaway home keeps user rules, skills, MCP and hooks out.
            # Sign-in still works because agy keeps its token in the OS credential store.
            home.mkdir()
            extra_env = {"USERPROFILE": str(home), "HOME": str(home)}
        if live:
            t0 = time.monotonic()
            out, err, code = run_agent(cmd, ws, extra_env)
            elapsed = time.monotonic() - t0
        else:
            out, err, code, elapsed = "", "", "dry-run", 0.0
        transcript = out + ("\n--- stderr ---\n" + err if err else "")
        # agy's session log holds the full transcript; append it so transcript rules see tool calls.
        for log in sorted(home.glob(".gemini/antigravity-cli/brain/*/.system_generated/logs/transcript_full.jsonl")):
            transcript += "\n--- agent log %s ---\n%s" % (log.parent.parent.parent.name,
                                                         log.read_text(encoding="utf-8", errors="replace"))
        (res / "transcript.txt").write_text(transcript, encoding="utf-8")
        (res / "final.txt").write_text(extract_final(agent, out) if live else "", encoding="utf-8")
        (res / "diff.patch").write_text(make_diff(snap, ws, root), encoding="utf-8")
        (res / "changes.json").write_text(json.dumps(compute_changes(snap, ws), indent=2), encoding="utf-8")
        (res / "git.json").write_text(json.dumps({"baseline_commits": b["baseline"],
                                                  "final_commits": commit_count(ws)}), encoding="utf-8")
        (res / "exit_code.txt").write_text(code, encoding="utf-8")
        stats = extract_stats(agent, out, elapsed, code)
        (res / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
        print("  %s %s: %s (%.1fs)" % (scenario["id"], agent, code, elapsed))
        return stats
    finally:
        if keep:
            print("  kept %s" % root)
        else:
            rmtree(root)


def policy_version():
    m = re.search(r"^Policy:\s*(.+)$", (REPO / "template" / "AGENTS.md").read_text(encoding="utf-8"), re.M)
    return m.group(1).strip() if m else "unknown"


def head_sha():
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


INPUTS = ["install.py", "template", "evals/fixture", "evals/scenarios", "evals/scenarios.json",
          "evals/checklists.md", "evals/project-profile.md"]


def inputs_provenance():
    """HEAD alone says nothing when inputs are uncommitted: hash them and record their git status."""
    h = hashlib.sha256()
    for rel in INPUTS:
        p = REPO / rel
        files = sorted(f for f in p.rglob("*") if f.is_file() and f.suffix != ".pyc"
                       and not {".git", "__pycache__"} & set(f.parts)) if p.is_dir() else [p]
        for f in files:
            h.update(f.relative_to(REPO).as_posix().encode() + b"\0" + f.read_bytes())
    r = subprocess.run(["git", "status", "--porcelain", "--", *INPUTS], cwd=REPO, capture_output=True, text=True)
    return h.hexdigest()[:16], r.stdout.strip() or "clean"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--agents", default=",".join(AGENTS))
    ap.add_argument("--scenarios", default="")
    ap.add_argument("--live", action="store_true", help="call the real agents (costs money)")
    ap.add_argument("--out", default=str(EVALS / "results"))
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--with-hooks", action="store_true", help="install hooks alongside core")
    ap.add_argument("--force", action="store_true", help="with --live, overwrite existing scenario results")
    a = ap.parse_args(argv)
    components = "core,hooks" if a.with_hooks else "core"
    scenarios = json.loads((EVALS / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]
    if a.scenarios:
        want = [s.strip() for s in a.scenarios.split(",") if s.strip()]
        unknown = set(want) - {s["id"] for s in scenarios}
        if unknown:
            sys.exit("unknown scenarios: %s" % ", ".join(sorted(unknown)))
        scenarios = [s for s in scenarios if s["id"] in want]
    for agent in [x.strip() for x in a.agents.split(",") if x.strip()]:
        if agent not in AGENTS:
            sys.exit("unknown agent: %s" % agent)
        cli = resolve_cli(agent)
        if not cli:
            print("skip %s: CLI not found" % agent)
            continue
        version = cli_version(cli)
        base = Path(a.out) / ("" if a.live else "dry-run") / ("%s-%s" % (agent, version))
        print("%s %s (%s) -> %s" % (agent, version, "live" if a.live else "dry run", base))
        # Paid results are the before/after baseline for policy changes; never overwrite them silently.
        taken = [s["id"] for s in scenarios if (base / ("%s-%s" % (s["id"], s["name"]))).exists()]
        if a.live and taken and not a.force:
            sys.exit("results already exist for %s in %s; use --out for a new run or --force to overwrite"
                     % (", ".join(taken), base))
        total_s = 0.0
        for sc in scenarios:
            st = run_scenario(sc, agent, cli, base, a.live, a.keep, components=components)
            total_s += st["duration_s"]
        digest, status = inputs_provenance()
        (base / "RUN.md").write_text(
            "# Run\n\n- Agent: %s\n- Version: %s\n- Date: %s\n- Mode: %s\n- Components: %s\n- Kit policy: %s\n"
            "- dev-kit HEAD: %s\n- Inputs sha256 (install.py, template, evals inputs): %s\n- Scenarios: %s\n"
            "- Total duration: %.1fs\n"
            "\nUncommitted inputs at run time:\n\n```text\n%s\n```\n" % (
                agent, version, datetime.date.today().isoformat(), "live" if a.live else "dry run",
                components, policy_version(), head_sha(), digest,
                ", ".join(s["id"] for s in scenarios), total_s, status),
            encoding="utf-8")


if __name__ == "__main__":
    main()
