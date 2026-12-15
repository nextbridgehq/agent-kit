# Changelog

The kit version is `__version__` in `install.py`; the policy version is in `template/AGENTS.md`. They change separately.

## 1.4.0 (unreleased)

Policy version unchanged (1.1.0).

- New opt-in `hooks` component: a guard script asks for approval before dependency installs (including `curl … | sh`), commits, pushes and deploys. Claude Code asks; Gemini CLI and Codex block. Antigravity has no hook support. See [docs/ENFORCEMENT.md](docs/ENFORCEMENT.md).
- New acceptance eval suite in `evals/` (14 scenarios; dry run by default), with published results for Claude Code, Antigravity and Codex in the README.
- `--components` accepts spaces after commas (`core, hooks`).
- Graphify reruns skip `pip install` when the pinned version is already in the venv.
- Error text stored in `install-state.json` no longer holds absolute project or home paths.
- The state file's temporary copy is removed before writing, so a link planted there is not followed.
- Template bytecode caches (`__pycache__`) are never installed.
- Guard: `gh repo create … --push` needs approval; `cargo run -- install` no longer does.
- Docs: what to commit from `.agent-kit/`, and a quarterly pin review.
- Docs: the guard asks even for an action the user named, and headless runs turn that ask into a denial.

## 1.3.1

First version in this repository: the installer, policy 1.1.0, the medium- and high-severity audit fixes, an MIT license and CI on Windows, macOS and Linux with Python 3.10–3.13.
