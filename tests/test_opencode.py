import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True  # keep __pycache__ out of template/


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


installer = load('installer', KIT / 'install.py')
guard = load('guard', KIT / 'template/.agent-kit/hooks/guard.py')


class OpenCodeTests(unittest.TestCase):
    def invoke(self, root, components, *args):
        with redirect_stdout(io.StringIO()):
            return installer.main(['--project', str(root), '--agents', 'opencode',
                                   '--components', components, *args])

    def test_core_shares_agents_md_and_writes_no_other_adapter(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(self.invoke(root, 'core', '--apply'), 0)
            self.assertTrue((root / 'AGENTS.md').exists())
            for name in ('CLAUDE.md', '.gemini', 'opencode.json', installer.HOOK_SCRIPT):
                self.assertFalse((root / name).exists(), name)
            self.assertEqual(installer.skill_scopes(['opencode']), ['.agents'])

    def test_context7_and_ask_rules_share_one_config(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(self.invoke(root, 'core,context7,hooks', '--apply'), 0)
            config = json.loads((root / 'opencode.json').read_text())
            self.assertEqual(config['$schema'], 'https://opencode.ai/config.json')
            self.assertEqual(config['mcp']['servers']['context7'],
                             {'type': 'remote', 'url': installer.CONTEXT7_URL})
            self.assertTrue(config['permissions'])
            for rule in config['permissions']:
                self.assertEqual(rule['action'], 'shell')
                self.assertEqual(rule['effect'], 'ask')
                self.assertTrue(rule['resource'].endswith(' *'))
            self.assertFalse((root / installer.HOOK_SCRIPT).exists())  # no guard: OpenCode cannot run it
            state = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(state['hooks'], {'agents': ['opencode']})
            before = (root / 'opencode.json').read_text()
            self.assertEqual(self.invoke(root, 'core,context7,hooks', '--apply'), 0)
            self.assertEqual((root / 'opencode.json').read_text(), before)

    def test_existing_jsonc_is_merged_and_user_rules_kept_first(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            user = {'model': 'x/y', 'permissions': [
                {'action': 'shell', 'resource': 'git *', 'effect': 'allow'}]}
            (root / 'opencode.jsonc').write_text(json.dumps(user), encoding='utf-8')
            self.assertEqual(self.invoke(root, 'hooks', '--apply'), 0)
            self.assertFalse((root / 'opencode.json').exists())
            config = json.loads((root / 'opencode.jsonc').read_text())
            self.assertEqual(config['model'], 'x/y')
            # OpenCode applies the last matching rule, so the kit's asks must follow the user's allow.
            self.assertEqual(config['permissions'][0], user['permissions'][0])
            self.assertEqual(len(config['permissions']), 1 + len(installer.OPENCODE_ASK))
            for rule in config['permissions'][1:]:
                self.assertEqual((rule['action'], rule['effect']), ('shell', 'ask'))

    def test_deny_rule_is_not_downgraded_and_later_allow_warns(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            deny = {'action': 'shell', 'resource': 'git push *', 'effect': 'deny'}
            (root / 'opencode.json').write_text(json.dumps({'permissions': [deny]}), encoding='utf-8')
            self.assertEqual(self.invoke(root, 'hooks', '--apply'), 0)
            perms = json.loads((root / 'opencode.json').read_text())['permissions']
            self.assertIn(deny, perms)
            self.assertNotIn({'action': 'shell', 'resource': 'git push *', 'effect': 'ask'}, perms)
            perms.append({'action': 'shell', 'resource': 'git *', 'effect': 'allow'})
            (root / 'opencode.json').write_text(json.dumps({'permissions': perms}), encoding='utf-8')
            import io as _io
            from contextlib import redirect_stderr
            err = _io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(self.invoke(root, 'hooks', '--apply'), 0)
            self.assertIn('allow rule after', err.getvalue())

    def test_jsonc_with_comments_or_conflicts_stops_before_writing(self):
        cases = ['{\n  // team settings\n  "model": "x/y"\n}\n',
                 json.dumps({'mcp': {'servers': {'context7': {'type': 'local', 'command': ['x']}}}}),
                 json.dumps({'permissions': {'shell': 'ask'}})]
        for text in cases:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / 'opencode.jsonc').write_text(text, encoding='utf-8')
                with self.assertRaises(ValueError):
                    self.invoke(root, 'core,context7,hooks', '--apply')
                self.assertEqual((root / 'opencode.jsonc').read_text(), text)
                self.assertFalse((root / 'AGENTS.md').exists())

    def test_every_ask_rule_is_an_action_the_guard_gates(self):
        for command in installer.OPENCODE_ASK:
            with self.subTest(command=command):
                self.assertIsNotNone(guard.classify(command + ' x'))
        self.assertIsNotNone(guard.classify('opencode mcp add context7'))
        self.assertIsNotNone(guard.classify('opencode plugin install x'))
        self.assertIsNotNone(guard.classify('opencode upgrade'))
        self.assertIsNone(guard.classify('opencode mcp list'))


if __name__ == '__main__':
    unittest.main()
