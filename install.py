#!/usr/bin/env python3
"""Portable kit installer. Preview by default; reuses global installs, never adds any."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
import uuid
import os
import re
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import urllib.request
import urllib.error

__version__ = '1.4.0'
KIT = Path(__file__).resolve().parent
PINS = {
    'superpowers': ('https://github.com/obra/superpowers.git',
                   '8ca22dba9a94f28898bbce59f2537ff4d87c747d'),
    'trail-code': ('https://github.com/trailhq/Trail-Code.git',
                   '79c3b288cffd4719dcdce683f0d2a1a96c583578'),
    # Official repository of the PyPI graphifyy package; commit of tag v0.9.73 (matches VERSIONS).
    'graphify': ('https://github.com/Graphify-Labs/graphify.git',
                 'ef4450d9c28acb2b8cdc22d369c1777b77148eef'),
}
VERSIONS = {'trail-code': '0.30.5', 'graphify': '0.9.73', 'context7': '0.5.12'}
# The template SKILLS.md recommended set; `--superpowers-skills all` copies the whole catalog.
SUPERPOWERS_DEFAULT = ('systematic-debugging', 'verification-before-completion', 'brainstorming',
                       'writing-plans', 'executing-plans', 'test-driven-development',
                       'requesting-code-review')
GLOBAL_CLIS = {'trail-code': 'trail', 'graphify': 'graphify'}
CONTEXT7_URL = 'https://mcp.context7.com/mcp'
AGENTS = ('codex', 'claude', 'gemini', 'antigravity', 'opencode', 'grok', 'kiro')
HOOK_SCRIPT = Path('.agent-kit/hooks/guard.py')
# attribution component: a git commit-msg hook that drops AI co-author trailers at commit time.
GIT_HOOK = Path('.agent-kit/githooks/commit-msg')
HOOKS_PATH = '.agent-kit/githooks'
DISCOVERY_CHECKS = {
    'codex': 'Restart at the project root; ask for the policy version, profile, and available skills.',
    'claude': 'Restart; inspect /context and the skill menu for the selected project skills.',
    'gemini': 'Restart or /memory reload; inspect /memory show and available skills.',
    'antigravity': 'Restart; inspect active rules and skills in the Customizations UI.',
    'opencode': 'Restart at the project root (`opencode reload`); run `opencode debug config` and ask '
                'for the policy version and available skills.',
    'grok': 'Trust the folder (`grok --trust` or the prompt); run `grok inspect` and confirm it lists '
            'AGENTS.md, the .agents/skills skills and any Context7 server.',
    'kiro': 'Restart or open the project in Kiro; check Agent Steering, Skills and MCP servers, '
            'then ask for the policy version and available skills.',
}
# OpenCode has no hook that can veto a shell call from a command, so the hooks component adds
# these as `ask` permission rules in opencode.json. Narrower than the guard: prefix match only.
OPENCODE_ASK = (
    'git commit', 'git push', 'git merge', 'git rebase', 'git cherry-pick', 'git revert', 'git am',
    'npm install', 'npm i', 'npm ci', 'npm add', 'npm uninstall', 'npm update', 'npm publish',
    'pnpm install', 'pnpm add', 'pnpm update', 'yarn add', 'yarn install', 'yarn upgrade',
    'bun add', 'bun install', 'pip install', 'pip3 install', 'python -m pip install',
    'uv add', 'uv pip install', 'poetry add', 'cargo add', 'cargo install', 'go get', 'go install',
    'gem install', 'composer require', 'dotnet add', 'brew install', 'winget install',
    'choco install', 'apt install', 'apt-get install', 'docker push', 'twine upload',
    'kubectl apply', 'terraform apply', 'vercel deploy', 'gh release', 'gh pr merge',
)
OPENCODE_NEW = '{"$schema": "https://opencode.ai/config.json"}'
HOOK_CHECKS = {
    'claude': 'Accept the workspace trust dialog; ask for `git status && git commit --dry-run` '
              'and confirm a permission prompt names the agent-kit guard.',
    'gemini': 'Accept the new-hook warning; ask for `git commit --dry-run` and confirm it is blocked.',
    'codex': 'Trust the project, review and trust the hook in /hooks (again after each kit update); '
             'ask for `git commit --dry-run` and confirm it is blocked.',
    'opencode': 'Ask for `git commit --dry-run` and confirm OpenCode asks for permission first '
                '(`opencode run` has no one to answer; see docs/ENFORCEMENT.md).',
    'grok': 'Trust the folder and its hooks (`/hooks-trust`); check /hooks lists the guard, then '
            'ask for `git commit --dry-run` and confirm Grok asks first.',
    'kiro': 'Reload hooks in Kiro; ask for `git commit --dry-run` and confirm it is blocked.',
}


def skill_scopes(agents):
    scopes = []
    if any(agent != 'claude' for agent in agents):
        scopes.append('.agents')
    if 'claude' in agents:
        scopes.append('.claude')
    return scopes


def global_skill_dirs(agent):
    """User-level skill folders the agent loads. Only confirmed ones: a miss costs a duplicate copy,
    a wrong hit leaves the agent without the skill."""
    home = Path.home()
    shared = home / '.agents/skills'
    return {
        'claude': [Path(os.environ.get('CLAUDE_CONFIG_DIR') or home / '.claude') / 'skills'],
        'codex': [Path(os.environ.get('CODEX_HOME') or home / '.codex') / 'skills', shared],
        'gemini': [home / '.gemini/skills', shared],
        'antigravity': [home / '.gemini/config/skills'],
        'opencode': [home / '.config/opencode/skills', home / '.claude/skills', shared],
        'grok': [Path(os.environ.get('GROK_HOME') or home / '.grok') / 'skills'],
        'kiro': [Path(os.environ.get('KIRO_HOME') or home / '.kiro') / 'skills'],
    }[agent]


def claude_plugin_dirs(component):
    """Skill folders of the component's enabled, user-scoped Claude Code plugin."""
    config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    try:
        enabled = json.loads((config / 'settings.json').read_text(encoding='utf-8'))['enabledPlugins']
        plugins = json.loads((config / 'plugins/installed_plugins.json').read_text(encoding='utf-8'))['plugins']
        return [Path(entry['installPath']) / 'skills' for key, entries in plugins.items()
                if key.split('@')[0] == component and enabled.get(key) is True
                for entry in entries if entry.get('scope') == 'user']
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []  # unreadable registry: treat as not installed and copy into the project


def lacks_global(component, name, scope, agents):
    """Selected agents reading this scope that have no global copy of the skill."""
    readers = [a for a in agents if (a == 'claude') == (scope == '.claude')]
    return [a for a in readers if not any(
        (folder / name / 'SKILL.md').is_file()
        for folder in global_skill_dirs(a) + (claude_plugin_dirs(component) if a == 'claude' else []))]


def reuses_global(root, component, name, scope, agents):
    """Skip the project copy when every reader has the skill; existing project copies stay managed."""
    return not (root / scope / 'skills' / name).exists() and not lacks_global(component, name, scope, agents)


def global_cli(root, component):
    """(path, version) of a working CLI on PATH, or None. Being on PATH alone is not proof it runs."""
    found = shutil.which(GLOBAL_CLIS[component])
    if not found or (root / '.agent-kit/tools' / component).exists():
        return None
    found = Path(os.path.abspath(found))
    if found.is_relative_to(root) or '.agent-kit' in found.parts:  # a project's local tool, not global
        return None
    try:
        output = subprocess.run([str(found), '--version'], capture_output=True, check=True, timeout=30,
                                text=True, encoding='utf-8', errors='replace').stdout
    except (OSError, subprocess.SubprocessError):
        return None
    version = re.search(r'\d+(\.\d+)+\S*', output)
    return (found, version.group()) if version else None


def select_agents(root, requested):
    saved = guarded(root, root / '.agent-kit/agents.json')
    if requested is None and saved.exists():
        data = json.loads(saved.read_text(encoding='utf-8'))
        agents = data.get('agents') if isinstance(data, dict) else None
        if (not isinstance(agents, list) or not agents
                or any(not isinstance(a, str) or a not in AGENTS for a in agents)):
            raise ValueError(f'Invalid saved agent selection: {saved}')
        print('Using saved agent selection:', ', '.join(agents))
        return list(dict.fromkeys(agents))
    if requested is None or requested == 'auto':
        print('AUTO: evidence suggests installed/configured agents, not the active coding agent.')
        hints = {'codex': ('.codex',), 'claude': ('CLAUDE.md', '.claude'),
                 'gemini': ('GEMINI.md', '.gemini'), 'antigravity': ('.agent',),
                 'opencode': ('opencode.json', 'opencode.jsonc', '.opencode'), 'grok': ('.grok',),
                 'kiro': ('.kiro',)}
        suggested = []
        for agent in AGENTS:
            evidence = []
            executable = shutil.which(agent)
            if executable:
                evidence.append(f'executable: {executable}')
            for hint in hints[agent]:
                if (root / hint).exists():
                    evidence.append(f'project marker: {hint}')
            if evidence:
                suggested.append(agent)
                print(f'  {agent}: ' + '; '.join(evidence))
        if not suggested:
            print('  No agent-specific evidence found. Desktop apps may not expose a CLI.')
        print('AGENTS.md and .agents/ are shared; they do not identify a particular agent.')
        print('Markers may be stale or created by an earlier installer; review the suggestion.')
        if suggested:
            print('Suggested selection: --agents ' + ','.join(suggested))
        print(f'Choose --agents {",".join(AGENTS)} or --agents all explicitly.')
        return None
    agents = list(dict.fromkeys(part.strip().lower() for part in requested.split(',')))
    if agents == ['all']:
        return list(AGENTS)
    if not agents or any(agent not in AGENTS for agent in agents):
        raise ValueError(f'Invalid --agents; choose {",".join(AGENTS)}, all, or auto.')
    return agents


def run(command, cwd=None, capture=False):
    print('RUN:', subprocess.list2cmdline([str(x) for x in command]), flush=True)
    result = subprocess.run([str(x) for x in command], cwd=cwd, check=True,
                            text=True, encoding='utf-8', errors='replace',
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else None


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def write_state(path, state):
    """Persist installer state atomically so a failed write cannot truncate the prior record."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    try:
        temporary.unlink(missing_ok=True)  # a link planted here while npm/pip ran is removed, not followed
        temporary.write_text(json.dumps(state, indent=2) + '\n', encoding='utf-8')
        temporary.replace(path)
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def begin_component_attempt(state, component):
    record = state.setdefault(component, {})
    attempt_id = uuid.uuid4().hex
    record['last_attempt'] = {
        'id': attempt_id,
        'started_at': utc_now(),
        'status': 'in_progress',
    }
    return attempt_id


def finish_component_attempt(state, component, attempt_id, status, **details):
    record = state.setdefault(component, {})
    attempt = record.setdefault('last_attempt', {})
    attempt.update({'id': attempt_id, 'completed_at': utc_now(), 'status': status, **details})


def record_component_success(state, component, attempt_id, **details):
    record = state.setdefault(component, {})
    record['last_success'] = {'id': attempt_id, 'completed_at': utc_now(), **details}


def scrub(text, root):
    """Error text for install-state.json, which teams commit: no absolute machine paths."""
    text = str(text)
    for path, label in ((root, '<project>'), (Path.home(), '~')):
        # CalledProcessError shows the command via repr, which doubles Windows backslashes.
        for form in (str(path).replace('\\', '\\\\'), str(path)):
            text = text.replace(form, label)
    return text


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def is_link(path):
    """Symlink or Windows junction; Path.is_junction only exists from Python 3.12."""
    try:
        return path.is_symlink() or os.lstat(path).st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    except (FileNotFoundError, NotADirectoryError, AttributeError):  # no st_reparse_tag off Windows
        return False


def guarded(root, path):
    # Reject links/junctions even when they currently resolve within the project.
    current = path
    while current != root:
        if is_link(current):
            raise ValueError(f'Refusing linked destination: {current}')
        if current.parent == current:
            raise ValueError(f'Destination outside project: {path}')
        current = current.parent
    if not path.resolve().is_relative_to(root):
        raise ValueError(f'Destination escapes project: {path}')
    return path


def wire_adapter(relative, text):
    """Return adapter text that loads AGENTS.md, or None when it already does."""
    if relative == Path('CLAUDE.md'):
        # Claude Code reads only CLAUDE.md when both files exist, so it must import AGENTS.md.
        if any(line.strip() in ('@AGENTS.md', '@./AGENTS.md') for line in text.splitlines()):
            return None
        return (text + '\n' if text and not text.endswith('\n') else text) + '@AGENTS.md\n'
    data = json.loads(text)
    context = data.get('context', {}) if isinstance(data, dict) else None
    if not isinstance(context, dict):
        raise ValueError(f'Expected JSON object with a context object: {relative}')
    # Unset fileName means Gemini's default GEMINI.md; keep it so existing rules stay loaded.
    names = context.get('fileName', 'GEMINI.md')
    names = [names] if isinstance(names, str) else names
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise ValueError(f'Expected context.fileName to be a string or list of strings: {relative}')
    if 'AGENTS.md' in names:
        return None
    data['context'] = {**context, 'fileName': [*names, 'AGENTS.md']}
    return json.dumps(data, indent=2) + '\n'


def core_plan(root, keep, agents, recorded=None):
    """Plan (source, target) writes; a str source is merged adapter text, a Path is a template copy.

    recorded maps template paths to the hash of the copy installed earlier, so files the
    user never edited can be upgraded while edited ones still stop for a manual merge.
    """
    recorded = recorded or {}
    writes = []
    for source in sorted((KIT / 'template').rglob('*')):
        if not source.is_file():
            continue
        relative = source.relative_to(KIT / 'template')
        # Hooks are opt-in (hooks and attribution components); bytecode caches are never kit files.
        if (relative.parts[:2] in (HOOK_SCRIPT.parent.parts, GIT_HOOK.parent.parts)
                or '__pycache__' in relative.parts):
            continue
        if relative == Path('CLAUDE.md') and 'claude' not in agents:
            continue
        if relative.parts[0] == '.gemini' and 'gemini' not in agents:
            continue
        target = guarded(root, root / source.relative_to(KIT / 'template'))
        if target.exists():
            if not target.is_file():
                raise ValueError(f'Expected a file: {target}')
            if source.read_bytes() == target.read_bytes():
                continue
            if relative in (Path('CLAUDE.md'), Path('.gemini/settings.json')):
                # Additive merge, also under --keep-existing: a kept adapter must still load the policy.
                merged = wire_adapter(relative, target.read_text(encoding='utf-8'))
                if merged is not None:
                    writes.append((merged, target))
                continue
            if (target.name not in ('PROJECT.md', 'SKILLS.md')
                    and recorded.get(relative.as_posix()) == digest(target)):
                writes.append((source, target))
                continue
            # These files belong to the project after initial adoption.
            if target.name in ('PROJECT.md', 'SKILLS.md') or keep:
                print(f'KEEP: {target} (manual policy/settings review required)')
                continue
            raise ValueError(f'Existing file differs: {target}. Merge manually or use '
                             '--keep-existing to preserve it; no files were written.')
        writes.append((source, target))
    return writes


def staged_text(staged, path, new='{}'):
    """Content an earlier plan will write to path, else the file on disk, else new."""
    if path in staged:
        return staged[path]
    return path.read_text(encoding='utf-8') if path.exists() else new


def load_json(text, path):
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        # opencode.jsonc may hold comments, which rewriting would drop: the user merges by hand.
        raise ValueError(f'{path} is not plain JSON ({exc}); add the agent-kit entries '
                         'manually. No files were written.') from None


def opencode_config(root):
    """OpenCode reads opencode.json or opencode.jsonc at the project root; merge into the one in use."""
    jsonc = root / 'opencode.jsonc'
    if is_link(jsonc):
        raise ValueError(f'Refusing linked destination: {jsonc}')
    use_jsonc = jsonc.exists() and not (root / 'opencode.json').exists()
    return guarded(root, jsonc if use_jsonc else root / 'opencode.json')


def context7_plan(root, agents, core_writes):
    """Preflight all configurations before any project mutation."""
    staged = {dest: src if isinstance(src, str) else src.read_text(encoding='utf-8')
              for src, dest in core_writes}
    plans = []
    configs = {'claude': ('.mcp.json', ('mcpServers',), {'type': 'http', 'url': CONTEXT7_URL}),
               'gemini': ('.gemini/settings.json', ('mcpServers',), {'httpUrl': CONTEXT7_URL}),
               'antigravity': ('.agents/mcp_config.json', ('mcpServers',), {'serverUrl': CONTEXT7_URL}),
               # OpenCode 2 nests servers under mcp.servers; 1.x used mcp.<name> directly.
               'opencode': (None, ('mcp', 'servers'), {'type': 'remote', 'url': CONTEXT7_URL}),
               'kiro': ('.kiro/settings/mcp.json', ('mcpServers',), {'url': CONTEXT7_URL})}
    for agent in agents:
        if agent in ('codex', 'grok'):  # both take the same [mcp_servers.<name>] TOML table
            path = guarded(root, root / f'.{agent}/config.toml')
            old = path.read_text(encoding='utf-8') if path.exists() else ''
            block = f'\n[mcp_servers.context7]\nurl = "{CONTEXT7_URL}"\n'
            if old:
                try:
                    import tomllib
                except ImportError:
                    raise ValueError(f'Python 3.11+ required to safely merge existing {path}.')
                data = tomllib.loads(old)
                servers = data.get('mcp_servers', {})
                if not isinstance(servers, dict):
                    raise ValueError(f'Invalid mcp_servers in {path}')
                if 'context7' in servers:
                    entry = servers['context7']
                    if not isinstance(entry, dict) or entry.get('url') != CONTEXT7_URL or 'command' in entry:
                        raise ValueError(f'Conflicting Context7 configuration: {path}')
                    continue
                tomllib.loads(old + block)
            plans.append((path, old + block))
            continue
        relative, keys, entry = configs[agent]
        path = opencode_config(root) if agent == 'opencode' else guarded(root, root / relative)
        # Staged first: core may already be adding AGENTS.md wiring to this same file.
        data = load_json(staged_text(staged, path, OPENCODE_NEW if agent == 'opencode' else '{}'), path)
        servers = data
        for key in keys:
            if not isinstance(servers, dict) or not isinstance(servers.get(key, {}), dict):
                raise ValueError(f'Expected JSON object with {".".join(keys)} object: {path}')
            servers = servers.setdefault(key, {})
        if 'context7' in servers:
            existing = servers['context7']
            if (not isinstance(existing, dict) or 'command' in existing
                    or any(existing.get(key) != value for key, value in entry.items())):
                raise ValueError(f'Conflicting Context7 configuration: {path}')
            continue
        servers['context7'] = entry
        plans.append((path, json.dumps(data, indent=2) + '\n'))
    return plans


def hook_python(windows=None):
    is_nt = (os.name == 'nt') if windows is None else windows
    if is_nt:
        candidate = shutil.which('python')
        if candidate and 'windowsapps' not in candidate.lower():
            return 'python'
        return 'py' if shutil.which('py') else 'python'
    return 'python3'


def hook_configs():
    """Per agent: (config file, event, hook groups) that run the guard on shell tool calls."""
    python = hook_python()
    win_python = hook_python(windows=True) if os.name == 'nt' else 'python'
    script = HOOK_SCRIPT.as_posix()
    claude = [{'matcher': tool, 'hooks': [{
        'type': 'command', 'shell': shell, 'command': f'{python} "{root}/{script}" claude',
        'timeout': 30, 'onFailure': 'block'}]}
        for tool, shell, root in (('Bash', 'bash', '${CLAUDE_PROJECT_DIR}'),
                                  ('PowerShell', 'powershell', '$env:CLAUDE_PROJECT_DIR'))]
    return {
        'claude': ('.claude/settings.json', 'PreToolUse', claude),
        'gemini': ('.gemini/settings.json', 'BeforeTool', [{'matcher': '.*shell.*', 'hooks': [{
            'type': 'command', 'name': 'agent-kit-guard', 'command': f'{python} {script} gemini',
            'timeout': 10000}]}]),
        'codex': ('.codex/hooks.json', 'PreToolUse', [{'matcher': '^Bash$', 'hooks': [{
            'type': 'command', 'command': f'python3 {script} codex',
            'commandWindows': f'{win_python} {script} codex', 'timeout': 30}]}]),
        # Own file under .grok/hooks/, so the user's hook files are never rewritten.
        'grok': ('.grok/hooks/agent-kit.json', 'PreToolUse', [{'matcher': 'Bash', 'hooks': [{
            'type': 'command', 'command': f'{python} {script} grok', 'timeout': 30}]}]),
    }


def _opencode_pattern_matches(pattern, command):
    """True when an OpenCode shell rule pattern (trailing ` *` wildcard) covers command."""
    if not isinstance(pattern, str):
        return False
    import fnmatch
    if pattern.endswith(' *'):
        prefix = pattern[:-2]
        return command == prefix or command.startswith(prefix + ' ') or fnmatch.fnmatchcase(command, pattern)
    return fnmatch.fnmatchcase(command, pattern)


def _is_guard_command(command):
    return isinstance(command, str) and HOOK_SCRIPT.as_posix() in command


def _is_kiro_guard_entry(entry):
    if not isinstance(entry, dict):
        return False
    action = entry.get('action')
    return isinstance(action, dict) and _is_guard_command(action.get('command'))


def _is_previous_kiro_guard_entry(entry):
    script = HOOK_SCRIPT.as_posix()
    valid_cmds = {f'{py} {script} kiro' for py in ('python', 'python3', 'py')}
    return (isinstance(entry, dict)
            and entry.get('name') == 'agent-kit-guard'
            and entry.get('trigger') == 'PreToolUse'
            and entry.get('matcher') == '^(?:bash|execute_bash|shell)$'
            and isinstance(entry.get('action'), dict)
            and entry['action'].get('type') == 'command'
            and entry['action'].get('command') in valid_cmds
            and set(entry['action'].keys()) == {'type', 'command'}
            and set(entry.keys()) == {'name', 'trigger', 'matcher', 'action'})


def _is_guard_group(group):
    if not isinstance(group, dict):
        return False
    items = group.get('hooks')
    if not isinstance(items, list):
        return False
    return any(isinstance(h, dict) and (_is_guard_command(h.get('command'))
                                        or _is_guard_command(h.get('commandWindows')))
               for h in items)


def kiro_hook_entries():
    python = hook_python()
    script = HOOK_SCRIPT.as_posix()
    return [{'name': 'agent-kit-guard', 'trigger': 'PreToolUse',
             'matcher': '.*',
             'action': {'type': 'command', 'command': f'{python} {script} kiro'}}]


def opencode_rules():
    # `git commit *` also matches a bare `git commit` (OpenCode permission pattern rule).
    return [{'action': 'shell', 'resource': f'{command} *', 'effect': 'ask'} for command in OPENCODE_ASK]


def hooks_plan(root, agents, staged, recorded, keep):
    """Plan (target, content) writes for the guard script and each host's hook settings.

    content is a Path (copied byte for byte) or merged JSON text. Raises before any write on
    malformed settings. An existing guard entry is kept as is: it may be edited for another OS.
    """
    writes = []
    if 'opencode' in agents:
        path = opencode_config(root)
        shadow = root / '.opencode/opencode.json'
        if shadow.exists():
            print(f'WARNING: {shadow} exists and overrides rules in {path} (OpenCode loads it last).',
                  file=sys.stderr)
        data = load_json(staged_text(staged, path, OPENCODE_NEW), path)
        rules = data.setdefault('permissions', []) if isinstance(data, dict) else None
        if not isinstance(rules, list):
            raise ValueError(f'Expected JSON object with a permissions list: {path}')
        # Appended last because OpenCode applies the last matching rule.
        kit_rules = opencode_rules()
        missing = []
        for rule in kit_rules:
            if rule in rules:
                idx = rules.index(rule)
                cmd = rule['resource'][:-2]
                later_allow = [r for r in rules[idx + 1:] if isinstance(r, dict)
                               and r.get('action') == 'shell' and r.get('effect') == 'allow'
                               and _opencode_pattern_matches(r.get('resource'), cmd)]
                if later_allow:
                    print(f'WARNING: {path} has an allow rule after {rule["resource"]!r}; '
                          'OpenCode applies the last matching rule.', file=sys.stderr)
                continue
            cmd = rule['resource'][:-2]
            denied = any(isinstance(r, dict) and r.get('action') == 'shell'
                         and r.get('effect') == 'deny'
                         and _opencode_pattern_matches(r.get('resource'), cmd)
                         for r in rules)
            if denied:
                # Never downgrade an existing deny rule to ask.
                continue
            missing.append(rule)
        if missing:
            rules.extend(missing)
            writes.append((path, json.dumps(data, indent=2) + '\n'))
    if 'kiro' in agents:
        path = guarded(root, root / '.kiro/hooks/agent-kit.json')
        data = load_json(staged_text(staged, path, '{"version": "v1", "hooks": []}'), path)
        if not isinstance(data, dict) or data.setdefault('version', 'v1') != 'v1':
            raise ValueError(f'Expected JSON object with version "v1": {path}')
        entries = data.setdefault('hooks', [])
        if not isinstance(entries, list):
            raise ValueError(f'Expected JSON object with a hooks list: {path}')
        expected = kiro_hook_entries()
        ours = [entry for entry in entries if _is_kiro_guard_entry(entry)]
        if ours:
            if len(ours) == 1 and _is_previous_kiro_guard_entry(ours[0]):
                entries[entries.index(ours[0])] = expected[0]
                writes.append((path, json.dumps(data, indent=2) + '\n'))
            elif ours != expected:
                print(f'KEEP: {path} (existing agent-kit guard entry differs from this kit; '
                      'review it manually)')
        else:
            entries.extend(expected)
            writes.append((path, json.dumps(data, indent=2) + '\n'))
    if not set(agents) & (set(hook_configs()) | {'kiro'}):
        return writes
    source, target = KIT / 'template' / HOOK_SCRIPT, guarded(root, root / HOOK_SCRIPT)
    if not target.exists():
        writes.append((target, source))
    elif not target.is_file():
        raise ValueError(f'Expected a file: {target}')
    elif target.read_bytes() != source.read_bytes():
        if recorded.get(HOOK_SCRIPT.as_posix()) == digest(target):
            writes.append((target, source))
        elif keep:
            print(f'KEEP: {target} (edited guard script; review against the kit version)')
        else:
            raise ValueError(f'Existing file differs: {target}. Merge manually or use '
                             '--keep-existing to preserve it; no files were written.')
    for agent, (relative, event, groups) in hook_configs().items():
        if agent not in agents:
            continue
        path = guarded(root, root / relative)
        data = load_json(staged_text(staged, path), path)
        hooks = data.setdefault('hooks', {}) if isinstance(data, dict) else None
        entries = hooks.setdefault(event, []) if isinstance(hooks, dict) else None
        if not isinstance(entries, list):
            raise ValueError(f'Expected JSON object with a hooks.{event} list: {path}')
        ours = [group for group in entries if _is_guard_group(group)]
        if ours:
            if ours != groups:
                print(f'KEEP: {path} (existing agent-kit guard entry differs from this kit; '
                      'review it manually)')
            continue
        entries.extend(groups)
        writes.append((path, json.dumps(data, indent=2) + '\n'))
    return writes


def git_hooks_path(root):
    """Return core.hooksPath of the repository whose top level is root, or None when unset."""
    top = subprocess.run(['git', '-C', str(root), 'rev-parse', '--show-toplevel'],
                         capture_output=True, text=True, encoding='utf-8', errors='replace')
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != root:
        raise ValueError(f'The attribution component needs a git repository at the project root: {root}')
    current = subprocess.run(['git', '-C', str(root), 'config', '--get', 'core.hooksPath'],
                             capture_output=True, text=True, encoding='utf-8', errors='replace')
    if current.returncode == 0:
        return current.stdout.strip()
    if current.returncode == 1:
        return None
    raise ValueError(f'Failed to read core.hooksPath (git exit {current.returncode}): '
                     f'{current.stderr.strip()}')


def attribution_plan(root, recorded, keep):
    """Plan the commit-msg hook copy; core.hooksPath is set on apply after the preflight check."""
    source, target = KIT / 'template' / GIT_HOOK, guarded(root, root / GIT_HOOK)
    if not target.exists():
        return [(target, source)]
    if not target.is_file():
        raise ValueError(f'Expected a file: {target}')
    if target.read_bytes() == source.read_bytes():
        return []
    if recorded.get(GIT_HOOK.as_posix()) == digest(target):
        return [(target, source)]
    if keep:
        print(f'KEEP: {target} (edited commit hook; review against the kit version)')
        return []
    raise ValueError(f'Existing file differs: {target}. Merge manually or use '
                     '--keep-existing to preserve it; no files were written.')


def probe_context7():
    """Anonymous MCP protocol probe. Sends no project code, queries, or credentials."""
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}

    def request(payload):
        req = urllib.request.Request(CONTEXT7_URL, json.dumps(payload).encode(), headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            session = response.headers.get('Mcp-Session-Id')
            if session:
                headers['Mcp-Session-Id'] = session
            if 'id' not in payload:
                return None
            if 'text/event-stream' in response.headers.get('Content-Type', ''):
                for line in response:
                    if line.startswith(b'data:'):
                        data = json.loads(line[5:].strip())
                        if data.get('id') == payload['id']:
                            break
                else:
                    raise ValueError('Missing MCP response')
            else:
                data = json.load(response)
            if data.get('id') != payload['id'] or 'error' in data:
                raise ValueError('MCP request failed')
            return data['result']
    try:
        init = request({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
            'protocolVersion': '2025-03-26', 'capabilities': {},
            'clientInfo': {'name': 'portable-agent-kit-check', 'version': __version__}}})
        headers['MCP-Protocol-Version'] = init['protocolVersion']
        request({'jsonrpc': '2.0', 'method': 'notifications/initialized'})
        result = request({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list', 'params': {}})
        names = {tool['name'] for tool in result['tools']}
        if not {'resolve-library-id', 'query-docs'} <= names:
            raise ValueError('Expected documentation tools unavailable')
        return {'status': 'reachable', 'scope': 'anonymous initialize/tools-list; host loading and doc queries untested'}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {'status': 'failed', 'reason': type(exc).__name__,
                'hint': 'Check network, authentication/rate limits, and host MCP status; no secrets logged.'}


def checkout(root, name):
    url, revision = PINS[name]
    dest = guarded(root, root / '.agent-kit/tools/vendor' / name)
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        run(['git', 'clone', '--no-checkout', url, dest])
        run(['git', '-C', dest, 'checkout', '--detach', revision])
    actual = run(['git', '-C', dest, 'rev-parse', 'HEAD'], capture=True)
    dirty = run(['git', '-C', dest, 'status', '--porcelain'], capture=True)
    origin = run(['git', '-C', dest, 'remote', 'get-url', 'origin'], capture=True)
    if actual != revision or dirty or origin != url:
        raise ValueError(f'Unexpected or modified vendor checkout: {dest}; inspect manually.')
    return dest


def graphify_bundle(vendor, scope):
    """Assemble the Graphify skill as upstream's graphify/install.py does for this scope."""
    # .claude gets the Claude variant; shared .agents gets the generic Agent Skills variant.
    skill_file, host = ('skill.md', 'claude') if scope == '.claude' else ('skill-agents.md', 'agents')
    package = vendor / 'graphify'
    references = package / 'skills' / host / 'references'
    if not (package / skill_file).is_file() or not references.is_dir():
        raise ValueError(f'Missing upstream Graphify skill files for {scope}: {package}')
    return [(package / skill_file, Path('SKILL.md'))] + [
        (p, Path('references') / p.relative_to(references)) for p in references.rglob('*') if p.is_file()]


def copy_skills(root, vendor, component, agents=AGENTS, only=None, reuse=False):
    """Copy skills for the selected agents; only limits Superpowers to the named skills.

    reuse skips skills those agents already have globally. Returns the names kept in the project.
    """
    bundles = []  # (scope, skill name, [(source file, path inside the skill)])
    if component == 'graphify':
        names = ['graphify']
        bundles = [(scope, 'graphify', graphify_bundle(vendor, scope)) for scope in skill_scopes(agents)]
    else:
        if component == 'superpowers':
            sources = sorted(p for p in (vendor / 'skills').iterdir() if p.is_dir())
            if only is not None:
                missing = set(only) - {p.name for p in sources}
                if missing:
                    raise ValueError(f'Unknown Superpowers skills at the pinned revision: '
                                     f'{", ".join(sorted(missing))}')
                sources = [p for p in sources if p.name in only]
        else:
            candidates = [vendor / 'skills/trail-code', vendor / '.claude/skills/trail-code']
            sources = [p for p in candidates if p.is_dir()]
            if not sources:
                return []
        for source in sources:
            if not any(p.name.lower() == 'skill.md' for p in source.iterdir()):
                raise ValueError(f'Missing SKILL.md: {source}')
            files = [(p, p.relative_to(source)) for p in source.rglob('*') if p.is_file()]
            bundles += [(scope, source.name, files) for scope in skill_scopes(agents)]
        names = [p.name for p in sources]
    if reuse:
        bundles = [b for b in bundles if not reuses_global(root, component, b[1], b[0], agents)]
        names = [name for name in names if any(name == b[1] for b in bundles)]
    licenses = [(p, Path(p.name)) for p in vendor.iterdir()
                if p.is_file() and p.name.upper().startswith(('LICENSE', 'NOTICE'))]
    writes = []
    for scope, name, assets in bundles:
        dest = root / scope / 'skills' / name
        for src, relative in assets + licenses:
            if src.is_symlink():
                raise ValueError(f'Review upstream symlink before copying: {src}')
            if relative.name.lower() == 'skill.md':
                relative = relative.with_name('SKILL.md')
            target = guarded(root, dest / relative)
            if target.exists() and target.read_bytes() != src.read_bytes():
                raise ValueError(f'Existing skill differs: {target}; no skill overwrite performed.')
            if not target.exists():
                writes.append((src, target))
    for src, target in writes:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
    return names


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--components', default='core',
                        help='Comma-separated subset: core,superpowers,trail-code,graphify,context7,'
                             'hooks,attribution (default: core only)')
    parser.add_argument('--superpowers-skills', default=','.join(SUPERPOWERS_DEFAULT),
                        help='Comma-separated Superpowers skills to copy, or all (default: the '
                             'recommended set in .agent-kit/SKILLS.md)')
    parser.add_argument('--context7-mode', choices=('mcp', 'cli'), default='mcp',
                        help='Hosted MCP configuration (default) or local pinned ctx7 CLI')
    parser.add_argument('--check-context7', action='store_true',
                        help='With --apply, probe anonymous hosted MCP connectivity')
    parser.add_argument('--agents', help=f'{",".join(AGENTS)}; all; or auto (suggest only). '
                        'Omit to reuse saved selection or detect on first run.')
    parser.add_argument('--apply', action='store_true', help='Authorize planned writes/downloads/installs')
    parser.add_argument('--project-copies', action='store_true',
                        help='Install skills and CLIs into the project even when the selected agents '
                             'already have them globally (for shared repositories)')
    parser.add_argument('--keep-existing', action='store_true',
                        help='Preserve differing template files; requires manual policy/settings merge')
    args = parser.parse_args(argv)
    components = list(dict.fromkeys(part.strip() for part in args.components.split(',') if part.strip()))
    if not components or set(components) - {'core', 'context7', 'hooks', 'attribution', *PINS}:
        parser.error('Invalid component selection')
    if args.check_context7 and 'context7' not in components:
        parser.error('--check-context7 requires the context7 component')
    only = (None if args.superpowers_skills.strip() == 'all'
            else [name.strip() for name in args.superpowers_skills.split(',') if name.strip()])
    if only == []:
        parser.error('--superpowers-skills needs skill names or all')
    # abspath normalizes `..`, so only a real link makes resolve() differ below.
    root = Path(os.path.abspath(args.project.expanduser()))
    if root.is_symlink() or root.resolve() != root:
        raise ValueError('Use the real project path, not a symlink/junction path')
    if root == KIT or KIT.is_relative_to(root) or root.is_relative_to(KIT):
        raise ValueError('Choose a project outside the kit directory')
    if root.exists() and not root.is_dir():
        raise ValueError('Project must be a directory')
    for path in ('.agent-kit/tools', '.agent-kit/install-state.json',
                 '.agent-kit/INSTALLED.md', '.agent-kit/agents.json', '.gitignore'):
        guarded(root, root / path)
    agents = select_agents(root, args.agents)
    if agents is None:
        if args.apply:
            raise ValueError('Auto detection requires explicit --agents before applying; no changes made.')
        print('PREVIEW: detection only; rerun with explicit --agents for a full installation plan.')
        return 0
    state_path = guarded(root, root / '.agent-kit/install-state.json')
    state = json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else {}
    if not isinstance(state, dict):
        raise ValueError(f'Invalid installer state: {state_path}')
    core_state = state.get('core')
    recorded = core_state.get('templates') if isinstance(core_state, dict) else None
    recorded = recorded if isinstance(recorded, dict) else {}
    writes = core_plan(root, args.keep_existing, agents, recorded) if 'core' in components else []
    mcp_writes = (context7_plan(root, agents, writes)
                  if 'context7' in components and args.context7_mode == 'mcp' else [])
    staged = {dest: src if isinstance(src, str) else src.read_text(encoding='utf-8')
              for src, dest in writes}
    staged.update(dict(mcp_writes))
    hook_writes = (hooks_plan(root, agents, staged, recorded, args.keep_existing)
                   if 'hooks' in components else [])
    attribution_writes = (attribution_plan(root, recorded, args.keep_existing)
                          if 'attribution' in components else [])
    reuse = not args.project_copies
    # Skill names known before download; None means the whole Superpowers catalog. The Trail-Code
    # pin ships no skill, so only its CLI matters.
    wanted = {'superpowers': only and list(dict.fromkeys(only)), 'graphify': ['graphify'], 'trail-code': []}
    clis = {name: global_cli(root, name) for name in GLOBAL_CLIS if reuse and name in components}

    def reused_skills(name, names):
        found = {scope: [skill for skill in names if reuses_global(root, name, skill, scope, agents)]
                 for scope in skill_scopes(agents)} if reuse else {}
        return {scope: skills for scope, skills in found.items() if skills}

    reused = {name: reused_skills(name, wanted[name] or []) for name in components if name in PINS}
    # Download a source only when some skill, or the Trail-Code CLI, is not already global.
    fetch = [name for name in reused if (not clis.get(name) if name == 'trail-code' else
             wanted[name] is None or sum(map(len, reused[name].values()))
             < len(wanted[name]) * len(skill_scopes(agents)))]
    print('APPLY' if args.apply else 'PREVIEW', root)
    print('Agents:', ', '.join(agents))
    print('Skill destinations:', ', '.join(scope + '/skills' for scope in skill_scopes(agents)))
    print('Existing adapters/skills for deselected agents are preserved; selection does not disable them.')
    print('Components:', ', '.join(components))
    for src, dest in writes:
        print('MERGE AGENTS.md wiring:' if isinstance(src, str)
              else 'UPDATE (unedited kit file):' if dest.exists() else 'CREATE:', dest)
    if 'superpowers' in components:
        print('Superpowers skills:', 'all' if only is None else ', '.join(only))
    for dest, _ in mcp_writes:
        print('MERGE Context7:', dest)
    for dest, content in hook_writes:
        print(('UPDATE guard script:' if dest.exists() else 'CREATE guard script:')
              if isinstance(content, Path) else 'MERGE approval hooks:', dest)
    for dest, _ in attribution_writes:
        print('UPDATE commit hook:' if dest.exists() else 'CREATE commit hook:', dest)
    if 'attribution' in components:
        print(f'Attribution: strips Co-Authored-By trailers at commit time; sets core.hooksPath to '
              f'{HOOKS_PATH} (current value checked on apply; a different value stops the run).')
    if 'hooks' in components:
        if set(agents) & (set(hook_configs()) | {'kiro'}):
            print('Approval hooks: ask before installs, commits, pushes, deploys '
                  '(Claude and Grok ask; Gemini, Codex and Kiro block).')
        if 'opencode' in agents:
            print('Approval hooks: OpenCode gets `ask` shell permission rules for common install, '
                  'commit, push and deploy commands (prefix match; not the guard script).')
        if 'antigravity' in agents:
            print('Approval hooks: Antigravity has no hook support; not configured.')
    if 'context7' in components:
        print('Context7 mode:', args.context7_mode, '(no credentials stored)')
        if args.context7_mode == 'cli':
            print('Local ctx7 version:', VERSIONS['context7'])
        print('Connectivity check:', 'requested on apply' if args.check_context7 else 'not requested')
    for name in components:
        if name in PINS:
            print(f'{name}: {PINS[name][0]} @ {PINS[name][1]}' if name in fetch
                  else f'{name}: source not needed')
            for scope, skills in reused[name].items():
                print(f'  REUSE global skills (no copy in {scope}/skills): {", ".join(skills)}')
            for scope in skill_scopes(agents):
                for skill in wanted[name] or []:
                    if skill not in reused[name].get(scope, []):
                        missing = lacks_global(name, skill, scope, agents) if reuse else []
                        print(f'  PROJECT copy: {scope}/skills/{skill}'
                              + (f' (not global for {", ".join(missing)})' if missing else ''))
            if wanted[name] is None and reuse:
                print('  Skills already global for the selected agents are skipped after download.')
            if clis.get(name):
                print(f'  REUSE global CLI: {clis[name][0]} (version {clis[name][1]}; kit pins {VERSIONS[name]})')
            elif name in VERSIONS:
                print(f'  CLI version {VERSIONS[name]}, installed under .agent-kit/tools/')
    if any(reused.values()) or any(clis.values()):
        print('Global copies exist only on this machine and are not checked against the pinned revisions. '
              'Use --project-copies for a repository shared with others.')
    print('No global installation, graph build, model API calls, commits, or deployments.')
    print('Package managers may execute upstream installation scripts when --apply is used.')

    # Validate every installer-controlled tool destination before any project mutation.
    # This complements the per-write guarded() checks and prevents a pre-existing
    # linked package/venv prefix from being reached after core files are written.
    if 'trail-code' in components:
        guarded(root, root / '.agent-kit/tools/trail-code')
    if 'graphify' in components:
        guarded(root, root / '.agent-kit/tools/graphify')
    if 'context7' in components and args.context7_mode == 'cli':
        guarded(root, root / '.agent-kit/tools/context7')
    if set(components) & set(PINS):
        guarded(root, root / '.agent-kit/tools/vendor')
    if not args.apply:
        print('Preview only: no writes or downloads. Add --apply to execute.')
        return 0
    if sys.version_info < (3, 10):
        raise ValueError('Python 3.10+ required')
    if (fetch or 'attribution' in components) and not shutil.which('git'):
        raise ValueError('Install Git first, then rerun.')
    if 'attribution' in components:
        # Preflight: refuse before any write when another hooks directory is already configured.
        current_hooks = git_hooks_path(root)
        if current_hooks not in (None, HOOKS_PATH):
            raise ValueError(f'core.hooksPath is already {current_hooks!r}; the attribution component '
                             'will not replace it. Move the commit-msg logic there by hand. '
                             'No files were written.')
        if current_hooks is None:
            hooks_dir = Path(run(['git', '-C', str(root), 'rev-parse', '--git-path', 'hooks'], capture=True))
            if not hooks_dir.is_absolute():
                hooks_dir = root / hooks_dir
            existing = sorted(p.name for p in hooks_dir.iterdir()
                              if not p.name.endswith('.sample')
                              and (p.is_file() or p.is_symlink())) if hooks_dir.is_dir() else []
            if existing:
                raise ValueError(f'.git/hooks already has active hook(s) ({", ".join(existing)}); '
                                 'setting core.hooksPath would disable them. Move them to '
                                 f'{HOOKS_PATH} or integrate the commit-msg logic by hand. No files were written.')
        git_dir = Path(run(['git', '-C', str(root), 'rev-parse', '--git-dir'], capture=True))
        common_dir = Path(run(['git', '-C', str(root), 'rev-parse', '--git-common-dir'], capture=True))
        if (git_dir if git_dir.is_absolute() else root / git_dir).resolve() != (
                common_dir if common_dir.is_absolute() else root / common_dir).resolve():
            print('WARNING: running in a linked git worktree; setting core.hooksPath modifies '
                  'the shared repository config for all worktrees.', file=sys.stderr)
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    if (('trail-code' in components and not clis.get('trail-code'))
            or ('context7' in components and args.context7_mode == 'cli')):
        if not npm or not shutil.which('node'):
            raise ValueError('Local Node tools require Node.js 20+ and npm; install these first.')
        major = int(run(['node', '--version'], capture=True).lstrip('v').split('.')[0])
        if major < 20:
            raise ValueError('Local Node tools require Node.js 20+')
        if major % 2:
            print(f'WARNING: Node.js {major} is not an LTS release; npm may refuse it. '
                  'Prefer an even-numbered LTS release.', file=sys.stderr)
    state.setdefault('_schema_version', 2)
    for src, dest in writes:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(src, str):
            dest.write_text(src, encoding='utf-8')
        else:
            shutil.copy2(src, dest)
    for dest, content in mcp_writes + hook_writes:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, Path):
            shutil.copy2(content, dest)
        else:
            dest.write_text(content, encoding='utf-8')
    for dest, source in attribution_writes:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)
        if os.name != 'nt':
            os.chmod(dest, 0o755)  # git runs hooks only when executable
    if 'attribution' in components:
        hook_target = guarded(root, root / GIT_HOOK)
        if os.name != 'nt' and hook_target.is_file():
            os.chmod(hook_target, 0o755)  # git runs hooks only when executable (even on reruns)
        run(['git', '-C', root, 'config', 'core.hooksPath', HOOKS_PATH])
        state['attribution'] = {'hooks_path': HOOKS_PATH, 'script': GIT_HOOK.as_posix()}
    if 'hooks' in components:
        raw_previous = state.get('hooks', {}).get('agents', []) if isinstance(state.get('hooks'), dict) else []
        previous = raw_previous if isinstance(raw_previous, list) else []
        hosted = [a for a in agents if a in hook_configs() or a in ('opencode', 'kiro')]
        if hosted:
            record = {'agents': list(dict.fromkeys([*previous, *hosted]))}
            if set(record['agents']) & (set(hook_configs()) | {'kiro'}):  # OpenCode alone gets rules, no guard
                record['script'] = HOOK_SCRIPT.as_posix()
            state['hooks'] = record
    if {'core', 'hooks', 'attribution'} & set(components):
        # Record kit files that match the template so a later kit version can upgrade them.
        templates = KIT / 'template'
        for source in templates.rglob('*'):
            relative = source.relative_to(templates)
            if not source.is_file() or '__pycache__' in relative.parts:
                continue
            target = root / relative
            if is_link(target):
                continue
            if target.is_file() and target.read_bytes() == source.read_bytes():
                recorded[relative.as_posix()] = digest(source)
        state['core'] = {'templates': recorded}
        write_state(state_path, state)
    tools_dir = guarded(root, root / '.agent-kit/tools')
    tools_dir.mkdir(parents=True, exist_ok=True)
    ignore = root / '.gitignore'
    old_ignore = ignore.read_text(encoding='utf-8') if ignore.exists() else ''
    if '/.agent-kit/tools/' not in old_ignore.splitlines():
        ignore.write_text(old_ignore + ('\n' if old_ignore and not old_ignore.endswith('\n') else '')
                          + '/.agent-kit/tools/\n', encoding='utf-8')
    for component in components:
        if component in ('core', 'hooks', 'attribution'):
            continue
        attempt_id = begin_component_attempt(state, component)
        try:
            # Persist the in-progress marker before invoking any external installer.
            write_state(state_path, state)
            if component == 'context7':
                if args.context7_mode == 'cli':
                    prefix = guarded(root, tools_dir / 'context7')
                    run([npm, 'install', '--prefix', prefix, '--no-audit', '--no-fund',
                         f'ctx7@{VERSIONS["context7"]}'])
                    run(['node', prefix / 'node_modules/ctx7/dist/index.js', '--help'])
                verification = probe_context7() if args.check_context7 else {'status': 'not_checked'}
                record = state.setdefault('context7', {})
                record.update({'mode': args.context7_mode, 'agents': agents,
                               'endpoint': CONTEXT7_URL, 'verification': verification,
                               'cli_version': VERSIONS['context7'] if args.context7_mode == 'cli' else None,
                               'host_discovery': 'not_checked'})
                finish_component_attempt(state, component, attempt_id, 'success',
                                         verification_status=verification['status'])
                record_component_success(state, component, attempt_id,
                                         verification_status=verification['status'],
                                         mode=args.context7_mode)
                try:
                    write_state(state_path, state)
                except Exception as state_exc:
                    finish_component_attempt(state, component, attempt_id, 'state_persistence_failed',
                                             error_type=type(state_exc).__name__,
                                             error=scrub(state_exc, root), persistence_failure=True)
                    try:
                        write_state(state_path, state)
                    except Exception as retry_exc:
                        print('WARNING: installation state could not be updated after successful Context7 installation: '
                              f'{retry_exc}. The component may be installed, but durable state is incomplete.',
                              file=sys.stderr)
                    raise
                print('Context7 verification:', verification['status'])
                continue

            vendor = checkout(root, component) if component in fetch else None
            cli = clis.get(component)
            if cli:
                print(f'Reusing global CLI: {cli[0]} ({cli[1]})')
            elif component == 'trail-code':
                prefix = guarded(root, tools_dir / 'trail-code')
                package = prefix / 'node_modules/@trailhq/trail-code/package.json'
                installed = json.loads(package.read_text())['version'] if package.exists() else None
                if installed != VERSIONS['trail-code']:
                    run([npm, 'install', '--prefix', prefix, '--no-audit', '--no-fund',
                         f'@trailhq/trail-code@{VERSIONS["trail-code"]}'])
                run(['node', prefix / 'node_modules/@trailhq/trail-code/dist/bin/trail.js', '--help'])
            elif component == 'graphify':
                env = guarded(root, tools_dir / 'graphify')
                python = env / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
                executable = env / ('Scripts/graphify.exe' if os.name == 'nt' else 'bin/graphify')
                if not python.exists():
                    run([sys.executable, '-m', 'venv', '--without-pip', env])
                try:
                    installed = run([python, '-c', 'import importlib.metadata as m; '
                                     'print(m.version("graphifyy"))'], capture=True)
                except subprocess.CalledProcessError:
                    installed = None
                if installed != VERSIONS['graphify']:
                    pip = [python, '-m', 'pip']
                    try:
                        run([python, '-m', 'ensurepip', '--default-pip'])
                    except subprocess.CalledProcessError:
                        # Some Pythons lack ensurepip's bundled wheels; their own pip can fill the venv.
                        print('ensurepip failed; using the pip of', sys.executable)
                        pip = [sys.executable, '-m', 'pip', '--python', python]
                    run([*pip, 'install', f'graphifyy=={VERSIONS["graphify"]}'])
                run([executable, '--help'])
            skills = copy_skills(root, vendor, component, agents, only, reuse) if vendor else []
            if wanted[component] is None and reuse:  # catalog names are known only after checkout
                reused[component] = reused_skills(
                    component, sorted(p.name for p in (vendor / 'skills').iterdir() if p.is_dir()))
            # Record pins only for what the project holds; reused parts get their own entry.
            previous = state.get(component, {})
            # A run for other agents must not drop the record of copies made earlier.
            earlier = previous.get('skills') if isinstance(previous, dict) else None
            skills += [name for name in (earlier if isinstance(earlier, list) else [])
                       if isinstance(name, str) and name not in skills
                       and any((root / scope / 'skills' / name).is_dir() for scope in ('.agents', '.claude'))]
            revision = PINS[component][1] if vendor else previous.get('revision') if skills else None
            cli_version = None if cli else VERSIONS.get(component)
            previous_agents = previous.get('agents', []) if isinstance(previous, dict) else []
            last_attempt = previous.get('last_attempt', {}) if isinstance(previous, dict) else {}
            state[component] = {'source': PINS[component][0], 'revision': revision,
                                'cli_version': cli_version, 'skills': skills,
                                'agents': list(dict.fromkeys([*previous_agents, *agents])),
                                'last_attempt': last_attempt,
                                'last_success': previous.get('last_success') if isinstance(previous, dict) else None}
            if reused[component] or cli:
                state[component]['reused_global'] = {'skills': reused[component],
                                                     'cli_version': cli[1] if cli else None}
            finish_component_attempt(state, component, attempt_id, 'success')
            record_component_success(state, component, attempt_id,
                                     source=PINS[component][0], revision=revision,
                                     cli_version=cli_version)
            try:
                write_state(state_path, state)
            except Exception as state_exc:
                finish_component_attempt(state, component, attempt_id, 'state_persistence_failed',
                                         error_type=type(state_exc).__name__,
                                         error=scrub(state_exc, root), persistence_failure=True)
                try:
                    write_state(state_path, state)
                except Exception as retry_exc:
                    print('WARNING: installation state could not be updated after successful component installation: '
                          f'{retry_exc}. The component may be installed, but durable state is incomplete.',
                          file=sys.stderr)
                raise
        except Exception as exc:
            # Preserve the last successful record while explicitly recording a failed component operation.
            if state.get(component, {}).get('last_attempt', {}).get('status') == 'in_progress':
                finish_component_attempt(state, component, attempt_id, 'failed',
                                         error_type=type(exc).__name__, error=scrub(exc, root))
            try:
                write_state(state_path, state)
            except Exception as state_exc:
                print('WARNING: installation state could not be updated after failure: '
                      f'{state_exc}. Previous state, if any, may only describe an earlier success.',
                      file=sys.stderr)
            raise
    report = guarded(root, root / '.agent-kit/INSTALLED.md')
    report.write_text('# Installer record\n\nSee install-state.json for successful components.\n\n'
                     f'Selected agents: {", ".join(agents)}. Skill destinations: '
                     f'{", ".join(scope + "/skills" for scope in skill_scopes(agents))}. Full upstream sources '
                     'and supporting assets remain in .agent-kit/tools/vendor. Resolve any missing '
                     'upstream cross-skill references there. CLI tools under .agent-kit/tools are not on PATH.\n\n'
                     'Review duplicate global/plugin skills, populate PROJECT.md and SKILLS.md, '
                     'and verify discovery in each agent. Existing preserved policies/settings need '
                     'manual merging. Installation does not certify policy adoption.\n', encoding='utf-8')
    checks = '\n'.join(f'- {agent}: {DISCOVERY_CHECKS[agent]}' for agent in agents)
    if 'hooks' in components:
        checks += ''.join(f'\n- {agent} hooks: {HOOK_CHECKS[agent]}' for agent in agents
                          if agent in HOOK_CHECKS)
    with report.open('a', encoding='utf-8') as stream:
        stream.write('\n## Discovery checks (not yet performed)\n\n' + checks + '\n')
        installed = {name: state[name]['skills'] for name in PINS
                     if isinstance(state.get(name), dict) and state[name].get('skills')}
        if installed:
            stream.write('\n## Installed skills (approved via --apply; record revisions in SKILLS.md)\n\n'
                         + ''.join(f'- {name}: {", ".join(skills)}\n' for name, skills in installed.items()))
        lines = []
        for name in PINS:
            record = state[name].get('reused_global') if isinstance(state.get(name), dict) else None
            if record:
                lines += [f'- {name} ({scope}/skills not written): {", ".join(skills)}\n'
                          for scope, skills in record['skills'].items()]
                if record['cli_version']:
                    lines.append(f'- {name} CLI: `{GLOBAL_CLIS[name]}` {record["cli_version"]} on PATH\n')
        if lines:
            stream.write('\n## Reused global installs (only on the machine that ran the installer)\n\n'
                         + ''.join(lines) + '\nTeammates and CI need their own, or rerun with --project-copies.\n')
        if 'context7' in components:
            stream.write('\nContext7: ' + args.context7_mode + '; endpoint check: '
                         + state['context7']['verification']['status']
                         + '. Restart selected agents and inspect their MCP tools. In CLI mode use '
                         '`node .agent-kit/tools/context7/node_modules/ctx7/dist/index.js --help`. '
                         'Host loading and documentation queries remain untested. No credentials stored.\n')
    if ('context7' in components and state['context7']['verification']['status'] == 'failed'):
        print('Configuration saved, but Context7 connectivity check failed. See install-state.json.')
        return 1
    agents_state = guarded(root, root / '.agent-kit/agents.json')
    agents_state.write_text(json.dumps({'agents': agents}, indent=2) + '\n', encoding='utf-8')
    print(checks)
    print('Installation finished. Complete the project profile, inventory, and agent discovery checks.')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f'ERROR: {exc}\nStopped. Earlier successful steps may remain; inspect before rerunning.',
              file=sys.stderr)
        sys.exit(1)
