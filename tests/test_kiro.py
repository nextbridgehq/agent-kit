import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1]
GUARD = KIT / 'template/.agent-kit/hooks/guard.py'
sys.dont_write_bytecode = True  # keep __pycache__ out of template/


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


installer = load('installer', KIT / 'install.py')
guard = load('guard', GUARD)


class KiroTests(unittest.TestCase):
    def invoke(self, root, components, *args):
        with redirect_stdout(io.StringIO()):
            return installer.main(['--project', str(root), '--agents', 'kiro',
                                   '--components', components, *args])

    def test_core_shares_agents_md_and_writes_no_kiro_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(self.invoke(root, 'core', '--apply'), 0)
            self.assertTrue((root / 'AGENTS.md').exists())
            for name in ('CLAUDE.md', '.kiro', installer.HOOK_SCRIPT):
                self.assertFalse((root / name).exists(), name)
            self.assertEqual(installer.skill_scopes(['kiro']), ['.agents'])

    def test_context7_and_guard_hook_install_idempotently(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(self.invoke(root, 'core,context7,hooks', '--apply'), 0)
            mcp = json.loads((root / '.kiro/settings/mcp.json').read_text())
            self.assertEqual(mcp['mcpServers']['context7'], {'url': installer.CONTEXT7_URL})
            hooks = json.loads((root / '.kiro/hooks/agent-kit.json').read_text())
            self.assertEqual(hooks['version'], 'v1')
            self.assertEqual(len(hooks['hooks']), 1)
            self.assertEqual(hooks['hooks'][0]['trigger'], 'PreToolUse')
            self.assertEqual(hooks['hooks'][0]['matcher'], '.*')
            self.assertTrue(hooks['hooks'][0]['action']['command'].endswith('.agent-kit/hooks/guard.py kiro'))
            self.assertTrue((root / installer.HOOK_SCRIPT).exists())
            state = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(state['hooks'], {'agents': ['kiro'], 'script': installer.HOOK_SCRIPT.as_posix()})
            before = [(root / p).read_text() for p in ('.kiro/settings/mcp.json', '.kiro/hooks/agent-kit.json')]
            self.assertEqual(self.invoke(root, 'core,context7,hooks', '--apply'), 0)
            after = [(root / p).read_text() for p in ('.kiro/settings/mcp.json', '.kiro/hooks/agent-kit.json')]
            self.assertEqual(after, before)

    def test_existing_config_preserves_entries_and_conflicts_raise(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.kiro/settings').mkdir(parents=True)
            (root / '.kiro/hooks').mkdir(parents=True)
            mcp_path = root / '.kiro/settings/mcp.json'
            mcp_path.write_text(json.dumps({'mcpServers': {'other': {'command': 'echo'}}}), encoding='utf-8')
            hook_path = root / '.kiro/hooks/agent-kit.json'
            user_hook = {'name': 'lint', 'trigger': 'PostFileSave', 'action': {'type': 'command', 'command': 'echo ok'}}
            hook_path.write_text(json.dumps({'version': 'v1', 'hooks': [user_hook]}), encoding='utf-8')
            self.assertEqual(self.invoke(root, 'core,context7,hooks', '--apply'), 0)
            mcp = json.loads(mcp_path.read_text())
            self.assertIn('other', mcp['mcpServers'])
            self.assertEqual(mcp['mcpServers']['context7'], {'url': installer.CONTEXT7_URL})
            hooks = json.loads(hook_path.read_text())
            self.assertEqual(hooks['hooks'][0], user_hook)
            self.assertEqual(hooks['hooks'][1]['matcher'], '.*')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.kiro/settings').mkdir(parents=True)
            mcp_path = root / '.kiro/settings/mcp.json'
            conflict = json.dumps({'mcpServers': {'context7': {'command': 'npx'}}})
            mcp_path.write_text(conflict, encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Conflicting Context7'):
                self.invoke(root, 'core,context7', '--apply')
            self.assertEqual(mcp_path.read_text(), conflict)
            self.assertFalse((root / 'AGENTS.md').exists())

    def test_invalid_hook_version_stops_before_write(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.kiro/hooks').mkdir(parents=True)
            hook_path = root / '.kiro/hooks/agent-kit.json'
            hook_path.write_text(json.dumps({'version': 'v2', 'hooks': []}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'version "v1"'):
                self.invoke(root, 'core,hooks', '--apply')
            self.assertFalse((root / 'AGENTS.md').exists())

    def run_guard(self, payload):
        return subprocess.run([sys.executable, str(GUARD), 'kiro'], input=json.dumps(payload),
                              capture_output=True, text=True)

    def test_guard_reads_kiro_payload_and_blocks(self):
        blocked = self.run_guard({'hook_event_name': 'preToolUse', 'tool_name': 'execute_bash',
                                  'tool_input': {'command': 'git push'}, 'permissionMode': 'default'})
        self.assertEqual((blocked.returncode, blocked.stdout), (2, ''))
        self.assertIn('needs approval', blocked.stderr)
        plain = self.run_guard({'tool_name': 'execute_bash', 'tool_input': {'command': 'pytest'}})
        self.assertEqual((plain.returncode, plain.stdout, plain.stderr), (0, '', ''))
        non_shell = self.run_guard({'tool_name': 'fs_read', 'tool_input': {'path': 'a.py'}})
        self.assertEqual((non_shell.returncode, non_shell.stdout, non_shell.stderr), (0, '', ''))

    def test_kiro_host_commands(self):
        self.assertIsNotNone(guard.classify('kiro mcp add x https://x'))
        self.assertIsNotNone(guard.classify('kiro-cli mcp install x'))
        self.assertIsNone(guard.classify('kiro mcp list'))


if __name__ == '__main__':
    unittest.main()
