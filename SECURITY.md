# Security policy

## Reporting a vulnerability

Report it privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability**. Please don't open a public issue for a security problem.

Useful details: the kit version (`__version__` in `install.py`), your OS and Python version, the command you ran, and what happened.

## Supported versions

Only the latest version on `main` gets fixes.

## Scope

In scope:

- `install.py` writing outside the chosen project, following a link or junction, or overwriting a file it should have refused.
- The approval guard (`template/.agent-kit/hooks/guard.py`) letting through a command that [docs/ENFORCEMENT.md](docs/ENFORCEMENT.md) says it gates.
- Secrets or machine paths written into files that are meant to be committed.

Out of scope:

- Code run by npm, pip or the upstream projects the installer fetches. Report those upstream.
- Bypasses that ENFORCEMENT.md already lists as known limits, such as a script that runs a gated command from inside Python.
- Agent behavior that ignores the policy. That's what the eval suite measures; open an ordinary issue.
