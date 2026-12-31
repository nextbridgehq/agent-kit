import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'install.py'
spec = importlib.util.spec_from_file_location('kit_install_reuse', SCRIPT)
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


def add_skill(folder, name, text='global'):
    (folder / name).mkdir(parents=True)
    (folder / name / 'SKILL.md').write_text(text)


class GlobalReuseTests(unittest.TestCase):
    """Runs against a temporary home, so results do not depend on this machine's installs."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.home, self.root, self.vendor = base / 'home', base / 'project', base / 'vendor'
        self.home.mkdir()
        for name in ('brainstorming', 'writing-plans'):
            add_skill(self.vendor / 'skills', name, 'upstream')
        env = {k: v for k, v in os.environ.items() if k not in ('CLAUDE_CONFIG_DIR', 'CODEX_HOME', 'GROK_HOME', 'KIRO_HOME')}
        env.update(HOME=str(self.home), USERPROFILE=str(self.home))
        patcher = patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def install(self, agents, *extra, components='superpowers', cli=None):
        """Return (stdout, checkout mock, commands run). cli is the global_cli result."""
        commands = []

        def command(args, **kwargs):
            commands.append([str(arg) for arg in args])
            return 'v22.0.0' if '--version' in args else ''
        out = io.StringIO()
        with patch.object(installer, 'checkout', return_value=self.vendor) as checkout, \
                patch.object(installer, 'run', side_effect=command), \
                patch.object(installer, 'global_cli', return_value=cli), \
                patch.object(installer.shutil, 'which', return_value='tool'), \
                contextlib.redirect_stdout(out):
            installer.main(['--project', str(self.root), '--agents', agents, '--components', components,
                            '--superpowers-skills', 'brainstorming,writing-plans', *extra])
        return out.getvalue(), checkout, commands

    def state(self, component='superpowers'):
        return json.loads((self.root / '.agent-kit/install-state.json').read_text())[component]

    def project_skills(self, scope):
        folder = self.root / scope / 'skills'
        return sorted(p.name for p in folder.iterdir()) if folder.exists() else []

    def plugin(self, enabled=True, scope='user'):
        install = self.home / 'plugin-cache/superpowers'
        for name in ('brainstorming', 'writing-plans'):
            add_skill(install / 'skills', name)
        (self.home / '.claude/plugins').mkdir(parents=True)
        (self.home / '.claude/settings.json').write_text(
            json.dumps({'enabledPlugins': {'superpowers@market': enabled}}))
        (self.home / '.claude/plugins/installed_plugins.json').write_text(json.dumps(
            {'plugins': {'superpowers@market': [{'scope': scope, 'installPath': str(install)}]}}))

    def test_relocated_agent_home_replaces_the_default(self):
        for agent, variable in (('grok', 'GROK_HOME'), ('kiro', 'KIRO_HOME')):
            add_skill(self.home / f'.{agent}/skills', 'brainstorming')
            self.assertEqual(installer.lacks_global('superpowers', 'brainstorming', '.agents', [agent]), [])
            with patch.dict(os.environ, {variable: str(self.home / 'moved')}):
                self.assertEqual(installer.lacks_global('superpowers', 'brainstorming', '.agents', [agent]), [agent])

    def test_full_reuse_downloads_and_copies_nothing(self):
        for name in ('brainstorming', 'writing-plans'):
            add_skill(self.home / '.agents/skills', name)
        preview, _, _ = self.install('codex,gemini')
        self.assertIn('REUSE global skills', preview)
        self.assertFalse(self.root.exists())
        _, checkout, _ = self.install('codex,gemini', '--apply')
        checkout.assert_not_called()
        self.assertEqual(self.project_skills('.agents'), [])
        self.assertEqual(self.state()['skills'], [])
        self.assertIsNone(self.state()['revision'])
        self.assertEqual(self.state()['reused_global']['skills'],
                         {'.agents': ['brainstorming', 'writing-plans']})
        self.assertIn('Reused global installs', (self.root / '.agent-kit/INSTALLED.md').read_text())

    def test_shared_scope_is_copied_when_one_agent_lacks_the_skill(self):
        add_skill(self.home / '.agents/skills', 'brainstorming')  # codex reads this, kiro does not
        out, checkout, _ = self.install('codex,kiro', '--apply')
        checkout.assert_called_once()
        self.assertIn('.agents/skills/brainstorming (not global for kiro)', out)
        self.assertEqual(self.project_skills('.agents'), ['brainstorming', 'writing-plans'])

    def test_only_missing_skills_are_copied(self):
        add_skill(self.home / '.claude/skills', 'brainstorming')
        self.install('claude', '--apply')
        self.assertEqual(self.project_skills('.claude'), ['writing-plans'])
        self.assertEqual(self.state()['skills'], ['writing-plans'])
        self.assertEqual(self.state()['reused_global']['skills'], {'.claude': ['brainstorming']})

    def test_whole_catalog_is_filtered_after_download(self):
        add_skill(self.home / '.claude/skills', 'brainstorming')
        self.install('claude', '--superpowers-skills', 'all', '--apply')
        self.assertEqual(self.project_skills('.claude'), ['writing-plans'])
        self.assertEqual(self.state()['reused_global']['skills'], {'.claude': ['brainstorming']})

    def test_claude_plugin_counts_only_when_enabled_for_the_user(self):
        self.plugin()
        self.install('claude', '--apply')
        self.assertEqual(self.project_skills('.claude'), [])
        settings = self.home / '.claude/settings.json'
        for unusable in ('{"enabledPlugins": {"superpowers@market": false}}', 'not json', '[]',
                         '{"enabledPlugins": []}'):
            settings.write_text(unusable)
            self.assertEqual(installer.claude_plugin_dirs('superpowers'), [])

    def test_project_scoped_plugin_is_not_global(self):
        self.plugin(scope='project')
        self.assertEqual(installer.claude_plugin_dirs('superpowers'), [])

    def test_project_copies_flag_ignores_global_installs(self):
        for name in ('brainstorming', 'writing-plans'):
            add_skill(self.home / '.agents/skills', name)
        self.install('codex', '--project-copies', '--apply')
        self.assertEqual(self.project_skills('.agents'), ['brainstorming', 'writing-plans'])
        self.assertNotIn('reused_global', self.state())

    def test_existing_project_copy_stays_managed_after_global_install(self):
        self.install('codex', '--apply')
        for name in ('brainstorming', 'writing-plans'):
            add_skill(self.home / '.agents/skills', name)
        self.install('codex', '--apply')
        self.assertEqual(self.state()['skills'], ['brainstorming', 'writing-plans'])
        self.assertEqual(self.state()['revision'], installer.PINS['superpowers'][1])

    def test_run_for_another_agent_keeps_the_record_of_project_copies(self):
        for reused in (['brainstorming', 'writing-plans'], ['brainstorming']):  # all, then only some
            with self.subTest(reused=reused):
                self.root = self.root.with_name(f'project{len(reused)}')
                shutil.rmtree(self.home / '.claude', ignore_errors=True)
                self.install('codex', '--apply')
                for name in reused:
                    add_skill(self.home / '.claude/skills', name)
                self.install('claude', '--apply')
                self.assertEqual(sorted(self.state()['skills']), ['brainstorming', 'writing-plans'])
                self.assertEqual(self.state()['revision'], installer.PINS['superpowers'][1])

    def test_global_cli_skips_npm_and_checkout(self):
        _, checkout, commands = self.install('codex', '--apply', components='trail-code',
                                             cli=(Path('trail'), '9.9.9'))
        checkout.assert_not_called()
        self.assertEqual(commands, [])
        self.assertIsNone(self.state('trail-code')['cli_version'])
        self.assertEqual(self.state('trail-code')['reused_global']['cli_version'], '9.9.9')

    def test_global_cli_must_run_and_live_outside_projects(self):
        ok = subprocess.CompletedProcess([], 0, stdout='graphify 0.9.130\n')
        outside = self.home / 'bin/graphify'
        cases = [(outside, {'return_value': ok}, '0.9.130'),
                 (outside, {'return_value': subprocess.CompletedProcess([], 0, stdout='hello')}, None),
                 (outside, {'side_effect': subprocess.CalledProcessError(1, 'graphify')}, None),
                 (outside, {'side_effect': subprocess.TimeoutExpired('graphify', 30)}, None),
                 (self.root / 'graphify', {'return_value': ok}, None),
                 (self.home / 'other/.agent-kit/tools/graphify/bin/graphify', {'return_value': ok}, None)]
        for found, behavior, expected in cases:
            with self.subTest(found=found, behavior=behavior), \
                    patch.object(installer.shutil, 'which', return_value=str(found)), \
                    patch.object(installer.subprocess, 'run', **behavior) as run:
                result = installer.global_cli(self.root, 'graphify')
                self.assertEqual(result and result[1], expected)
                if found != outside:
                    run.assert_not_called()  # never execute a binary planted in a project


if __name__ == '__main__':
    unittest.main()
