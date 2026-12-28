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


class GrokTests(unittest.TestCase):
    def invoke(self, root, components, *args):
        with redirect_stdout(io.StringIO()):
            return installer.main(['--project', str(root), '--agents', 'grok',
                                   '--components', components, *args])

    def test_core_shares_agents_md_and_writes_no_grok_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(self.invoke(root, 'core', '--apply'), 0)
            self.assertTrue((root / 'AGENTS.md').exists())
            for name in ('CLAUDE.md', '.grok', installer.HOOK_SCRIPT):
                self.assertFalse((root / name).exists(), name)
            self.assertEqual(installer.skill_scopes(['grok']), ['.agents'])

    @unittest.skipIf(sys.version_info < (3, 11), 'merging existing TOML needs tomllib (3.11+)')
    def test_context7_and_guard_hook_install_idempotently(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(self.invoke(root, 'core,context7,hooks', '--apply'), 0)
            config = (root / '.grok/config.toml').read_text()
            self.assertIn(f'[mcp_servers.context7]\nurl = "{installer.CONTEXT7_URL}"', config)
            hooks = json.loads((root / '.grok/hooks/agent-kit.json').read_text())
            pre = hooks['hooks']['PreToolUse']
            self.assertEqual(len(pre), 1)
            self.assertEqual(pre[0]['matcher'], 'Bash')
            self.assertTrue(pre[0]['hooks'][0]['command'].endswith('.agent-kit/hooks/guard.py grok'))
            self.assertTrue((root / installer.HOOK_SCRIPT).exists())
            state = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(state['hooks'], {'agents': ['grok'], 'script': installer.HOOK_SCRIPT.as_posix()})
            before = [(root / p).read_text() for p in ('.grok/config.toml', '.grok/hooks/agent-kit.json')]
            self.assertEqual(self.invoke(root, 'core,context7,hooks', '--apply'), 0)
            after = [(root / p).read_text() for p in ('.grok/config.toml', '.grok/hooks/agent-kit.json')]
            self.assertEqual(after, before)

    @unittest.skipIf(sys.version_info < (3, 11), 'merging existing TOML needs tomllib (3.11+)')
    def test_existing_config_keeps_comments_and_conflicts_raise(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.grok').mkdir()
            path = root / '.grok/config.toml'
            path.write_text('# mine\n[permission]\nallow = ["Bash(git *)"]\n')
            self.assertEqual(self.invoke(root, 'core,context7', '--apply'), 0)
            self.assertTrue(path.read_text().startswith('# mine\n[permission]'))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.grok').mkdir()
            path = root / '.grok/config.toml'
            conflict = '[mcp_servers.context7]\ncommand = "npx"\n'
            path.write_text(conflict)
            with self.assertRaisesRegex(ValueError, 'Conflicting Context7'):
                self.invoke(root, 'core,context7', '--apply')
            self.assertEqual(path.read_text(), conflict)
            self.assertFalse((root / 'AGENTS.md').exists())

    def run_guard(self, payload):
        return subprocess.run([sys.executable, str(GUARD), 'grok'], input=json.dumps(payload),
                              capture_output=True, text=True)

    def test_guard_reads_grok_payload(self):
        result = self.run_guard({'toolName': 'run_terminal_command', 'toolInput': {'command': 'git push'},
                                 'permissionMode': 'default'})
        self.assertEqual(result.returncode, 0)
        out = json.loads(result.stdout)
        self.assertEqual(out['decision'], 'ask')
        self.assertTrue(out.get('reason'))
        for mode in ('bypassPermissions', 'dontAsk'):
            bypass = self.run_guard({'toolInput': {'command': 'git push'}, 'permissionMode': mode})
            self.assertEqual((bypass.returncode, bypass.stdout), (2, ''))
            self.assertIn('needs approval', bypass.stderr)
        plain = self.run_guard({'toolInput': {'command': 'npm test'}, 'permissionMode': 'default'})
        self.assertEqual((plain.returncode, plain.stdout, plain.stderr), (0, '', ''))
        non_shell = self.run_guard({'toolName': 'read_file', 'toolInput': {'path': 'a.py'}})
        self.assertEqual((non_shell.returncode, non_shell.stdout, non_shell.stderr), (0, '', ''))

    def test_grok_host_commands(self):
        self.assertIsNotNone(guard.classify('grok mcp add x https://x'))
        self.assertIsNotNone(guard.classify('grok plugin install x'))
        self.assertIsNone(guard.classify('grok mcp list'))
        self.assertIsNone(guard.classify('grok inspect'))


if __name__ == '__main__':
    unittest.main()
