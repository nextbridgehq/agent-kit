# Contributing

Issues and pull requests are welcome. For a security problem, follow [SECURITY.md](SECURITY.md) instead.

## Ground rules

- **Standard library only.** `install.py`, the guard and the eval scripts must run on a bare Python 3.10+ with no `pip install`.
- **LF line endings.** `.gitattributes` enforces them; don't commit CRLF files.
- **Tests stay offline.** Run them before every pull request:

  ```text
  python -m unittest discover -s tests -v
  ```

  CI runs the same command on Windows, macOS and Linux with Python 3.10–3.13.

- **Add a test with every behavior change.** For guard rules, add the command to `GATED` or `ALLOWED` in `tests/test_hooks.py`.
- **Policy changes are versioned.** Editing `template/AGENTS.md` means bumping its policy version and re-running the evals for the agents listed in the README.
- **Update [CHANGELOG.md](CHANGELOG.md)** under the unreleased version.

## Evals

`python evals/run.py` is a dry run and calls no agent. `--live` drives the real agent CLI and uses your paid account.

Never commit raw eval output: run folders under `evals/results/` hold transcripts with local paths and are gitignored. Only the per-agent summary `evals/results/<agent>-<version>.md` is tracked, and it must contain no transcripts, paths or personal details.

## Pins

Third-party pins live in `install.py` (`PINS`, `VERSIONS`). Bump one only after the checks in the "Pin review" section of [docs/INSTALLER.md](docs/INSTALLER.md).
