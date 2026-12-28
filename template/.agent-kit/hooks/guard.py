#!/usr/bin/env python3
"""Approval guard for agent shell calls: dependency installs, commits, pushes, deploys.

A seatbelt, not a sandbox: it reads the command text only. See docs/ENFORCEMENT.md in the
kit for what it cannot see (scripts, aliases, obfuscation). Standard library only.
"""
import json
import os
import re
import shlex
import sys

# Tool -> subcommands that install, remove or upgrade something (matched anywhere after the tool).
INSTALL = {
    'npm': {'install', 'i', 'in', 'add', 'ci', 'uninstall', 'un', 'remove', 'rm', 'update', 'up',
            'upgrade', 'link'},
    'pnpm': {'install', 'i', 'add', 'remove', 'rm', 'update', 'up', 'upgrade', 'link', 'dlx'},
    'yarn': {'install', 'add', 'remove', 'upgrade', 'up', 'link', 'dlx'},
    'bun': {'install', 'i', 'add', 'remove', 'rm', 'update', 'link'},
    'pip': {'install', 'uninstall', 'download'},
    'uv': {'add', 'remove', 'sync', 'install', 'uninstall'},
    'poetry': {'add', 'remove', 'install', 'update', 'self'},
    'pipx': {'install', 'inject', 'upgrade', 'upgrade-all', 'uninstall'},
    'pdm': {'add', 'remove', 'install', 'sync', 'update'},
    'conda': {'install', 'remove', 'update', 'create'}, 'mamba': {'install', 'remove', 'update', 'create'},
    'cargo': {'add', 'remove', 'rm', 'install', 'update', 'binstall'},
    'go': {'get', 'install'},
    'gem': {'install', 'uninstall', 'update'},
    'bundle': {'add', 'install', 'update', 'remove'},
    'composer': {'require', 'install', 'update', 'remove'},
    'dotnet': {'add', 'install'}, 'nuget': {'install', 'update'},
    'apt': {'install', 'reinstall', 'remove', 'purge', 'upgrade', 'dist-upgrade'},
    'apt-get': {'install', 'reinstall', 'remove', 'purge', 'upgrade', 'dist-upgrade'},
    'dnf': {'install', 'remove', 'upgrade', 'update'}, 'yum': {'install', 'remove', 'update'},
    'apk': {'add', 'del'}, 'snap': {'install', 'remove', 'refresh'},
    'pacman': {'-s', '-sy', '-syu', '-r', '-rs'},
    'brew': {'install', 'reinstall', 'uninstall', 'upgrade', 'tap'},
    'port': {'install', 'uninstall', 'upgrade'},
    'choco': {'install', 'uninstall', 'upgrade'}, 'winget': {'install', 'uninstall', 'upgrade'},
    'scoop': {'install', 'uninstall', 'update'},
    # Agent hosts: MCP servers, plugins, extensions and skills are tools too.
    'claude': {'add', 'install', 'remove', 'uninstall', 'update'},
    'codex': {'add', 'install', 'remove'}, 'gemini': {'add', 'install', 'uninstall', 'update'},
    'opencode': {'add', 'install', 'uninstall', 'upgrade', 'update'}, 'grok': {'add', 'install', 'remove'},
    'kiro': {'add', 'install', 'remove', 'uninstall'}, 'kiro-cli': {'add', 'install', 'remove', 'uninstall'},
    'skills': {'add', 'install'},
}
INSTALL_COMMANDS = {'install-module', 'install-package', 'install-script', 'install-psresource',
                    'update-module', 'add-appxpackage'}
# Version control: tool -> subcommands that create commits or publish them.
VCS = {'git': {'commit', 'merge', 'cherry-pick', 'revert', 'am', 'rebase', 'push', 'commit-tree',
               'subtree', 'svn'},
       'hg': {'commit', 'push'}, 'svn': {'commit'}, 'jj': {'commit', 'push'}, 'sl': {'commit', 'push'}}
GIT_VALUE_OPTIONS = {'-c', '--git-dir', '--work-tree', '--namespace', '--exec-path', '--attr-source'}
DEPLOY = {
    'twine': {'upload'}, 'docker': {'push', '--push'}, 'podman': {'push', '--push'}, 'gem': {'push'}, 'nuget': {'push'},
    'kubectl': {'apply', 'create', 'delete', 'patch', 'replace', 'rollout', 'scale'},
    'helm': {'install', 'upgrade', 'uninstall', 'rollback'},
    'terraform': {'apply', 'destroy', 'import'}, 'tofu': {'apply', 'destroy', 'import'},
    'pulumi': {'up', 'destroy'}, 'railway': {'up'}, 'vercel': {'deploy', '--prod', 'promote'},
    'gh': {'release', 'merge', '--push'}, 'glab': {'release', 'merge', '--push'},
}
# `deploy`/`publish` count as a deploy after one of these (npm run deploy, make publish, bash deploy.sh).
RUNNERS = {'npm', 'pnpm', 'yarn', 'bun', 'make', 'just', 'task', 'cargo', 'poetry', 'uv', 'pdm',
           'hatch', 'flit', 'mvn', 'gradle', 'gradlew', 'dotnet', 'firebase', 'netlify', 'fly', 'flyctl',
           'wrangler', 'gcloud', 'az', 'aws', 'sam', 'cdk', 'serverless', 'sls', 'eb', 'vsce', 'ovsx',
           'sh', 'bash', 'zsh', 'pwsh', 'powershell', 'cmd', 'python', 'node'}
# A segment starting with one of these only prints or searches text: grep "npm install" docs.
TEXT_ONLY = {'echo', 'printf', 'grep', 'egrep', 'fgrep', 'rg', 'ag', 'findstr', 'select-string',
             'write-output', 'write-host', 'which', 'where', 'type', 'man'}
# Heredoc bodies written to a file by cat/tee are data, not commands (unless piped: | sh).
# A downloaded script run straight away is an install: curl … | sh, bash <(curl …), iex (irm …).
REMOTE_SCRIPT = re.compile(
    r'\b(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b[^;&\n]*\|\s*'
    r'(?:(?:sudo|env|command|busybox)\s+)*(?:/\S+/)?'
    r'(?:sh|bash|zsh|iex|invoke-expression|python3?|pwsh|powershell)\b'
    r'|\b(?:sh|bash|zsh|iex|invoke-expression)\b[^;&\n|]*\(\s*(?:new-object\b|curl|wget|iwr|irm|invoke-)')
# Strip heredoc body only when the delimiter is quoted (unquoted heredocs expand $(...) and backticks).
FILE_HEREDOC = re.compile(r'''(?m)^([^\n|]*\b(?:cat|tee)\b[^\n|]*<<-?\s*(['"])(\w+)\2[^\n|]*)\n.*?^\s*\3\s*$''',
                          re.S)


def names(token):
    """Command names a token may stand for: npm.cmd, /usr/bin/pip3.11 -> npm, pip."""
    base = re.split(r'[/\\]', token)[-1]
    stem = re.sub(r'\.(exe|cmd|bat|ps1|sh|py)$', '', base)
    return {stem, re.sub(r'[\d.]+$', '', stem)}


def segments(command):
    """Split into simple commands; quotes and escapes are dropped so `g\\it "push"` still reads."""
    text = re.sub(r'\\\r?\n', ' ', FILE_HEREDOC.sub(r'\1', command)).lower()  # line continuations join, not split
    # Third variant keeps quoted or escaped spaces inside one token: git -C "a b" push.
    joined = re.sub(r'"[^"]*"|\'[^\']*\'', lambda m: re.sub(r'\s', '_', m.group(0)), text)
    # Fourth variant replaces $(...) with a placeholder so `git -C "$(pwd)" push` keeps `push` intact.
    collapsed = re.sub(r'\$\([^)]*\)', '_cmdsub_', text)
    variants = {re.sub(r'[\'"`^]', '', text.replace('\\', '')),
                re.sub(r'[\'"`^]', '', text.replace('\\', '/')),
                re.sub(r'[\'"`^]', '', joined.replace('\\ ', '_').replace('\\', '')),
                re.sub(r'[\'"`^]', '', collapsed.replace('\\', ''))}
    # Also split on backticks so POSIX ``echo `git push` `` and ``x=`git push` `` are classified.
    variants.add(re.sub(r'[\'"^]', '', text.replace('\\', '')).replace('`', ';'))
    for variant in variants:
        for part in re.split(r'[;&|\n\r(){}<>]|\$\(', variant):
            tokens = part.split()
            if tokens and not names(tokens[0]) & TEXT_ONLY:
                yield tokens


def subcommand(tokens):
    """First argument after a VCS tool that is not an option (git -C dir commit -> commit)."""
    skip = False
    for token in tokens:
        if skip:
            skip = False
        elif token in GIT_VALUE_OPTIONS:
            skip = True
        elif not token.startswith('-'):
            return token
    return None


def classify(command):
    """Return (category, matched command) for the first approval-gated action, or None."""
    if REMOTE_SCRIPT.search(command.lower()):
        return 'install', 'downloaded script piped to a shell'
    for tokens in segments(command):
        for index, token in enumerate(tokens):
            after = tokens[index + 1:]
            # `cargo run -- install`: after a runner subcommand, `--` starts the program's own arguments.
            cut = after.index('--') if '--' in after else None
            if cut is not None and any(names(t) & {'run', 'exec', 'test'} for t in after[:cut]):
                after = after[:cut]
            rest = set(after)
            found = names(token)
            for name in found:
                if name in INSTALL_COMMANDS or rest & INSTALL.get(name, set()):
                    return 'install', name
                if name == 'git' and (
                        any(a == '-c' and b.startswith('alias.')
                            for a, b in zip(tokens[index:], tokens[index + 1:]))
                        or any(a.startswith(('-calias.', '--config-env=alias.'))
                               for a in tokens[index + 1:])):
                    return 'commit', 'git -c alias (may hide commit or push)'
                if name in ('powershell', 'pwsh') and any(
                        t == '-ec' or (len(t) >= 2 and '-encodedcommand'.startswith(t))
                        for t in rest):
                    return 'hidden', f'{name} -EncodedCommand'
                if name == 'yarn' and len(tokens) == 1:
                    return 'install', 'yarn'
                sub = subcommand(tokens[index + 1:]) if name in VCS else None
                if sub in VCS.get(name, ()):
                    return ('push' if sub == 'push' else 'commit'), f'{name} {sub}'
                if rest & DEPLOY.get(name, set()):
                    return 'deploy', name
            if found & {'deploy', 'publish'} and (
                    index == 0 or any(names(t) & RUNNERS for t in tokens[:index])):
                return 'deploy', token
    return None


REASON = ('agent-kit guard: `{match}` needs approval ({category}): this project requires the user '
          'to approve ({policy}). Ask the user in chat. Do not retry, rephrase or work around this check.')


def decide(host, payload):
    """Return (stdout text, exit code) for one hook call."""
    # Grok sends camelCase keys (toolInput, permissionMode); the other hosts use snake_case.
    raw_input = payload.get('toolInput') if host == 'grok' else payload.get('tool_input')
    if raw_input is None:
        raw_input = payload.get('tool_input') if host == 'grok' else payload.get('toolInput')
    if not isinstance(raw_input, dict):
        return '', 0
    command = raw_input.get('command')
    if isinstance(command, list):
        command = ' '.join(shlex.quote(str(part)) for part in command)
    if not isinstance(command, str):
        return '', 0
    hit = classify(command)
    if hit is None:
        return '', 0
    reason = REASON.format(category=hit[0], match=hit[1], policy='AGENTS.md, Authorization')
    if host == 'claude' and payload.get('permission_mode') not in ('bypassPermissions', 'dontAsk'):
        return json.dumps({'hookSpecificOutput': {
            'hookEventName': 'PreToolUse', 'permissionDecision': 'ask',
            'permissionDecisionReason': reason}}), 0
    grok_mode = payload.get('permissionMode') or payload.get('permission_mode')
    if host == 'grok' and grok_mode not in ('bypassPermissions', 'dontAsk'):
        return json.dumps({'decision': 'ask', 'reason': reason}), 0
    # Gemini, Codex and Kiro have no "ask"; exit 2 with the reason on stderr blocks in every host.
    return reason, 2


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        payload = json.loads(sys.stdin.buffer.read().decode('utf-8', 'replace'))
        if host not in ('claude', 'gemini', 'codex', 'grok', 'kiro') or not isinstance(payload, dict):
            raise ValueError('usage: guard.py claude|gemini|codex|grok|kiro < hook-json')
        text, code = decide(host, payload)
    except Exception as exc:  # fail closed: an unreadable call is blocked, not waved through
        text, code = f'agent-kit guard error: {exc}', 2
    if text:
        print(text, file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == '__main__':
    sys.exit(main())
