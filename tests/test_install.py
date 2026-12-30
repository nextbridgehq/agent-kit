import contextlib
import hashlib
import io
import subprocess
import sys
import tempfile
import unittest
import importlib.util
import json
from unittest.mock import patch
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'install.py'


def make_graphify_vendor(vendor, body='skill'):
    """Mirror the upstream Graphify-Labs/graphify layout at the pinned tag."""
    package = vendor / 'graphify'
    for host, skill_file in (('claude', 'skill.md'), ('agents', 'skill-agents.md')):
        (package / 'skills' / host / 'references').mkdir(parents=True)
        (package / 'skills' / host / 'references/query.md').write_text(f'{host} query')
        (package / skill_file).write_text(f'{body} {host}')
    (vendor / 'LICENSE').write_text('Apache-2.0')


class InstallerTests(unittest.TestCase):
    def invoke(self, target, *args):
        return subprocess.run([sys.executable, str(SCRIPT), '--project', str(target),
                               '--components', 'core', '--agents', 'all', *args], capture_output=True, text=True)

    def test_codex_only_skips_other_adapters_and_saves_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = self.invoke(root, '--agents', 'codex', '--apply')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((root / 'CLAUDE.md').exists())
            self.assertFalse((root / '.gemini').exists())
            self.assertEqual(json.loads((root / '.agent-kit/agents.json').read_text())['agents'], ['codex'])
            rerun = subprocess.run([sys.executable, str(SCRIPT), '--project', str(root),
                                    '--components', 'core', '--apply'], capture_output=True, text=True)
            self.assertEqual(rerun.returncode, 0, rerun.stderr)
            self.assertIn('saved', rerun.stdout.lower())
            self.assertFalse((root / 'CLAUDE.md').exists())

    def test_selected_adapters_only(self):
        for agents, claude, gemini in [('claude', True, False), ('gemini', False, True),
                                       ('antigravity', False, False), ('claude,gemini', True, True)]:
            with self.subTest(agents=agents), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                result = self.invoke(root, '--agents', agents, '--apply')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((root / 'CLAUDE.md').exists(), claude)
                self.assertEqual((root / '.gemini/settings.json').exists(), gemini)

    def test_auto_apply_is_read_only_and_requires_explicit_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'new'
            result = self.invoke(root, '--agents', 'auto', '--apply')
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(root.exists())
            self.assertIn('active', result.stdout.lower())

    def test_invalid_agents_rejected(self):
        for agents in ('unknown', 'auto,codex', 'all,claude', ''):
            with self.subTest(agents=agents), tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / 'new'
                result = self.invoke(root, '--agents', agents, '--apply')
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(root.exists())

    def test_preview_does_not_create_project(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'new project'
            result = self.invoke(target)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(target.exists())
            self.assertIn('PREVIEW', result.stdout)

    def test_core_apply_and_rerun_preserve_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'project with spaces'
            result = self.invoke(target, '--apply')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((target / 'AGENTS.md').exists())
            profile = target / '.agent-kit/PROJECT.md'
            profile.write_text('My project configuration', encoding='utf-8')
            result = self.invoke(target, '--apply')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(profile.read_text(), 'My project configuration')

    def test_conflict_stops_before_any_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            policy = target / 'AGENTS.md'
            policy.write_text('Existing rules', encoding='utf-8')
            result = self.invoke(target, '--apply')
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(policy.read_text(), 'Existing rules')
            self.assertFalse((target / '.agent-kit').exists())

    def test_accept_existing_policy_is_explicit(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            (target / 'AGENTS.md').write_text('Manually merged rules', encoding='utf-8')
            result = self.invoke(target, '--apply', '--keep-existing')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((target / 'AGENTS.md').read_text(), 'Manually merged rules')
            self.assertIn('manual', result.stdout.lower())

    def test_invalid_component_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.invoke(Path(folder) / 'new', '--components', 'unknown')
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((Path(folder) / 'new').exists())

    def test_components_list_tolerates_spaces(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.invoke(Path(folder) / 'new', '--components', 'core, hooks')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Components: core, hooks', result.stdout)

    def test_readme_kit_version_matches_installer(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        readme = (SCRIPT.parent / 'README.md').read_text(encoding='utf-8')
        self.assertIn(f'Kit version: {installer.__version__} ', readme)

    def test_package_failure_is_not_recorded_as_success(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def command(args, **kwargs):
                if args == ['node', '--version']:
                    return 'v22.0.0'
                raise subprocess.CalledProcessError(1, [str(arg) for arg in args])  # as run() passes it
            with patch.object(installer.shutil, 'which', return_value='tool'), \
                    patch.object(installer, 'checkout', return_value=root), \
                    patch.object(installer, 'run', side_effect=command):
                with self.assertRaises(subprocess.CalledProcessError):
                    installer.main(['--project', str(root), '--components', 'trail-code', '--agents', 'codex', '--apply'])
            state = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(state['trail-code']['last_attempt']['status'], 'failed')
            self.assertEqual(state['trail-code']['last_attempt']['error_type'], 'CalledProcessError')
            self.assertNotIn('last_success', state['trail-code'])
            # The state file is meant to be committed, so it must not hold machine paths.
            error = state['trail-code']['last_attempt']['error']
            self.assertIn('<project>', error)
            self.assertNotIn(str(root), error.replace('\\\\', '\\'))

    def test_skill_conflict_prevents_partial_skill_copy(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'project'
            vendor = Path(folder) / 'vendor'
            make_graphify_vendor(vendor, 'upstream')
            existing = root / '.claude/skills/graphify/SKILL.md'
            existing.parent.mkdir(parents=True)
            existing.write_text('custom')
            with self.assertRaises(ValueError):
                installer.copy_skills(root, vendor, 'graphify')
            self.assertEqual(existing.read_text(), 'custom')
            self.assertFalse((root / '.agents').exists())

    def test_skill_copies_follow_selected_agents(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        for agents, shared, claude in [(['claude'], False, True), (['codex'], True, False),
                                       (['gemini', 'antigravity'], True, False),
                                       (['codex', 'claude'], True, True)]:
            with self.subTest(agents=agents), tempfile.TemporaryDirectory() as folder:
                root = Path(folder) / 'project'
                vendor = Path(folder) / 'vendor'
                make_graphify_vendor(vendor)
                installer.copy_skills(root, vendor, 'graphify', agents)
                self.assertEqual((root / '.agents/skills/graphify/SKILL.md').exists(), shared)
                self.assertEqual((root / '.claude/skills/graphify/SKILL.md').exists(), claude)

    def test_graphify_skill_uses_upstream_host_variants(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        self.assertIn('github.com/Graphify-Labs/graphify', installer.PINS['graphify'][0])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'project'
            vendor = Path(folder) / 'vendor'
            make_graphify_vendor(vendor)
            self.assertEqual(installer.copy_skills(root, vendor, 'graphify', ['codex', 'claude']), ['graphify'])
            for scope, host in (('.claude', 'claude'), ('.agents', 'agents')):
                skill = root / scope / 'skills/graphify'
                self.assertEqual((skill / 'SKILL.md').read_text(), f'skill {host}')
                self.assertEqual((skill / 'references/query.md').read_text(), f'{host} query')
                self.assertTrue((skill / 'LICENSE').exists())

    def test_graphify_rerun_skips_pip_when_pinned_version_installed(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        for installed, pip_runs in ((installer.VERSIONS['graphify'], 0), ('0.1.0', 1), (None, 1)):
            with self.subTest(installed=installed), tempfile.TemporaryDirectory() as folder:
                root, vendor = Path(folder) / 'project', Path(folder) / 'vendor'
                make_graphify_vendor(vendor)
                calls = []
                def command(args, **kwargs):
                    calls.append(args)
                    if '-c' in args:
                        if installed is None:
                            raise subprocess.CalledProcessError(1, args)
                        return installed
                with patch.object(installer.shutil, 'which', return_value='tool'), \
                        patch.object(installer, 'checkout', return_value=vendor), \
                        patch.object(installer, 'run', side_effect=command):
                    installer.main(['--project', str(root), '--components', 'graphify',
                                    '--agents', 'codex', '--apply'])
                self.assertEqual(sum('pip' in args for args in calls), pip_runs)

    def test_graphify_uses_host_pip_when_ensurepip_fails(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        for leftover in (False, True):  # True: an earlier run died after creating python, before pip
            with self.subTest(leftover=leftover), tempfile.TemporaryDirectory() as folder:
                root, vendor = Path(folder) / 'project', Path(folder) / 'vendor'
                make_graphify_vendor(vendor)
                python = root / '.agent-kit/tools/graphify' / (
                    'Scripts/python.exe' if installer.os.name == 'nt' else 'bin/python')
                if leftover:
                    python.parent.mkdir(parents=True)
                    python.touch()
                calls = []
                def command(args, **kwargs):
                    calls.append([str(arg) for arg in args])
                    if '-c' in args or 'ensurepip' in args:
                        raise subprocess.CalledProcessError(1, args)
                with patch.object(installer.shutil, 'which', return_value='tool'), \
                        patch.object(installer, 'checkout', return_value=vendor), \
                        patch.object(installer, 'run', side_effect=command):
                    installer.main(['--project', str(root), '--components', 'graphify',
                                    '--agents', 'codex', '--apply'])
                self.assertEqual(sum('venv' in args for args in calls), 0 if leftover else 1)
                self.assertEqual([args for args in calls if 'install' in args],
                                 [[sys.executable, '-m', 'pip', '--python', str(python), 'install',
                                   f'graphifyy=={installer.VERSIONS["graphify"]}']])

    def test_graphify_missing_upstream_files_fail_before_copy(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'project'
            vendor = Path(folder) / 'vendor'
            (vendor / 'graphify').mkdir(parents=True)
            (vendor / 'graphify/skill.md').write_text('old fork layout')
            with self.assertRaises(ValueError):
                installer.copy_skills(root, vendor, 'graphify', ['claude'])
            self.assertFalse(root.exists())

    def test_kept_claude_md_gets_agents_import(self):
        for keep in ((), ('--keep-existing',)):
            with self.subTest(keep=keep), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / 'CLAUDE.md').write_text('# Team rules\nUse tabs.', encoding='utf-8')
                result = self.invoke(root, '--agents', 'claude', '--apply', *keep)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((root / 'CLAUDE.md').read_text(), '# Team rules\nUse tabs.\n@AGENTS.md\n')
                self.assertIn('MERGE AGENTS.md wiring', result.stdout)
                rerun = self.invoke(root, '--agents', 'claude', '--apply')
                self.assertEqual(rerun.returncode, 0, rerun.stderr)
                self.assertEqual((root / 'CLAUDE.md').read_text().count('@AGENTS.md'), 1)

    def test_preview_does_not_wire_existing_claude_md(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'CLAUDE.md').write_text('rules', encoding='utf-8')
            result = self.invoke(root, '--agents', 'claude')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('MERGE AGENTS.md wiring', result.stdout)
            self.assertEqual((root / 'CLAUDE.md').read_text(), 'rules')

    def test_existing_gemini_settings_gain_agents_md(self):
        cases = [({'theme': 'dark'}, ['GEMINI.md', 'AGENTS.md']),
                 ({'context': {'fileName': 'RULES.md', 'x': 1}}, ['RULES.md', 'AGENTS.md']),
                 ({'context': {'fileName': ['AGENTS.md', 'GEMINI.md']}}, ['AGENTS.md', 'GEMINI.md'])]
        for existing, expected in cases:
            with self.subTest(existing=existing), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / '.gemini').mkdir()
                path = root / '.gemini/settings.json'
                path.write_text(json.dumps(existing))
                result = self.invoke(root, '--agents', 'gemini', '--apply')
                self.assertEqual(result.returncode, 0, result.stderr)
                actual = json.loads(path.read_text())
                self.assertEqual(actual['context']['fileName'], expected)
                for key, value in existing.items():
                    if key != 'context':
                        self.assertEqual(actual[key], value)
                if 'x' in existing.get('context', {}):
                    self.assertEqual(actual['context']['x'], 1)

    def test_invalid_gemini_context_stops_before_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.gemini').mkdir()
            path = root / '.gemini/settings.json'
            path.write_text('{"context": {"fileName": [42]}}')
            result = self.invoke(root, '--agents', 'gemini', '--apply')
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(path.read_text(), '{"context": {"fileName": [42]}}')
            self.assertFalse((root / 'AGENTS.md').exists())

    def test_trail_code_without_bundled_skills_returns_empty(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'project'
            vendor = Path(folder) / 'vendor'
            vendor.mkdir(parents=True)
            self.assertEqual(installer.copy_skills(root, vendor, 'trail-code', ['codex', 'claude']), [])
            self.assertFalse((root / '.agents').exists())
            self.assertFalse((root / '.claude').exists())

    def test_auto_evidence_does_not_select_or_write(self):
        spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'CLAUDE.md').write_text('rules')
            with patch.object(installer.shutil, 'which', return_value=None):
                self.assertIsNone(installer.select_agents(root, 'auto'))
            self.assertFalse((root / '.agent-kit').exists())

    def test_invalid_saved_selection_fails_before_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.agent-kit').mkdir()
            saved = root / '.agent-kit/agents.json'
            saved.write_text('{"agents": [42]}')
            result = subprocess.run([sys.executable, str(SCRIPT), '--project', str(root),
                                     '--components', 'core', '--apply'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / 'AGENTS.md').exists())

    def test_changing_selection_preserves_old_adapters(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(self.invoke(root, '--apply').returncode, 0)
            result = self.invoke(root, '--agents', 'codex', '--apply')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((root / 'CLAUDE.md').exists())
            self.assertTrue((root / '.gemini/settings.json').exists())


if __name__ == '__main__':
    unittest.main()

def load_installer():
    spec = importlib.util.spec_from_file_location('kit_install', SCRIPT)
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    return installer


class MediumFindingRegressionTests(unittest.TestCase):
    def test_default_components_are_core_only(self):
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, str(SCRIPT), '--project', str(Path(folder) / 'p'),
                                     '--agents', 'codex'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Components: core\n', result.stdout)

    def test_superpowers_preview_shows_recommended_set(self):
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, str(SCRIPT), '--project', str(Path(folder) / 'p'),
                                     '--agents', 'codex', '--components', 'core,superpowers'],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Superpowers skills: systematic-debugging,', result.stdout)
            self.assertNotIn('using-superpowers', result.stdout)
            empty = subprocess.run([sys.executable, str(SCRIPT), '--project', str(Path(folder) / 'p'),
                                    '--agents', 'codex', '--superpowers-skills', ' , '],
                                   capture_output=True, text=True)
            self.assertNotEqual(empty.returncode, 0)

    def test_superpowers_copies_only_selected_skills(self):
        installer = load_installer()
        with tempfile.TemporaryDirectory() as folder:
            vendor = Path(folder) / 'vendor'
            for name in ('systematic-debugging', 'using-superpowers', 'writing-plans'):
                (vendor / 'skills' / name).mkdir(parents=True)
                (vendor / 'skills' / name / 'SKILL.md').write_text(name)
            root = Path(folder) / 'project'
            with self.assertRaises(ValueError):
                installer.copy_skills(root, vendor, 'superpowers', ['codex'], ['writing-plans', 'nope'])
            self.assertFalse(root.exists())
            names = installer.copy_skills(root, vendor, 'superpowers', ['codex'],
                                          ['writing-plans', 'systematic-debugging'])
            self.assertEqual(names, ['systematic-debugging', 'writing-plans'])
            self.assertFalse((root / '.agents/skills/using-superpowers').exists())
            all_root = Path(folder) / 'all'
            self.assertEqual(len(installer.copy_skills(all_root, vendor, 'superpowers', ['codex'], None)), 3)

    def test_unedited_kit_file_upgrades_but_edited_one_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            args = [sys.executable, str(SCRIPT), '--project', str(root), '--agents', 'codex']
            self.assertEqual(subprocess.run([*args, '--apply'], capture_output=True).returncode, 0)
            workflow = root / '.agent-kit/WORKFLOW.md'
            state_path = root / '.agent-kit/install-state.json'
            state = json.loads(state_path.read_text())
            self.assertIn('.agent-kit/WORKFLOW.md', state['core']['templates'])
            # Simulate a copy installed by an older kit version and recorded at that time.
            workflow.write_text('old kit workflow', encoding='utf-8')
            state['core']['templates']['.agent-kit/WORKFLOW.md'] = hashlib.sha256(
                workflow.read_bytes()).hexdigest()
            state_path.write_text(json.dumps(state))
            upgrade = subprocess.run([*args, '--apply'], capture_output=True, text=True)
            self.assertEqual(upgrade.returncode, 0, upgrade.stderr)
            self.assertIn('UPDATE (unedited kit file)', upgrade.stdout)
            template = SCRIPT.parent / 'template/.agent-kit/WORKFLOW.md'
            self.assertEqual(workflow.read_bytes(), template.read_bytes())
            workflow.write_text('my own edits', encoding='utf-8')
            edited = subprocess.run([*args, '--apply'], capture_output=True, text=True)
            self.assertNotEqual(edited.returncode, 0)
            self.assertEqual(workflow.read_text(), 'my own edits')

    @unittest.skipUnless(sys.platform == 'win32', 'junctions are Windows-only')
    def test_junction_inside_project_is_rejected(self):
        import _winapi
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'project'
            (root / 'real').mkdir(parents=True)
            _winapi.CreateJunction(str(root / 'real'), str(root / '.agent-kit'))
            result = subprocess.run([sys.executable, str(SCRIPT), '--project', str(root),
                                     '--agents', 'codex', '--apply'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('linked destination', result.stderr.lower())
            self.assertEqual(list((root / 'real').iterdir()), [])

    def test_relative_project_path_with_parent_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder) / 'work'
            work.mkdir()
            result = subprocess.run([sys.executable, str(SCRIPT), '--project', '../target',
                                     '--agents', 'codex', '--apply'], capture_output=True, text=True, cwd=work)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((Path(folder) / 'target/AGENTS.md').exists())

    def test_non_lts_node_warns(self):
        installer = load_installer()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def command(args, **kwargs):
                if args == ['node', '--version']:
                    return 'v25.2.1'
                raise subprocess.CalledProcessError(1, args)
            stderr = io.StringIO()
            with patch.object(installer.shutil, 'which', return_value='tool'), \
                    patch.object(installer, 'checkout', return_value=root), \
                    patch.object(installer, 'run', side_effect=command), \
                    contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(subprocess.CalledProcessError):
                    installer.main(['--project', str(root), '--components', 'trail-code',
                                    '--agents', 'codex', '--apply'])
            self.assertIn('not an LTS release', stderr.getvalue())


class FilesystemBoundaryRegressionTests(unittest.TestCase):
    def test_linked_package_prefix_is_rejected_before_project_mutation(self):
        components = [
            ('context7', ['--context7-mode', 'cli']),
            ('trail-code', []),
            ('graphify', []),
        ]
        for component, extra in components:
            with self.subTest(component=component), tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                root = base / 'project'
                root.mkdir()
                tools = root / '.agent-kit/tools'
                tools.mkdir(parents=True)
                outside = base / f'{component}-outside'
                outside.mkdir()
                link = tools / component
                try:
                    link.symlink_to(outside, target_is_directory=True)
                except (OSError, NotImplementedError) as exc:
                    self.skipTest(f'symlinks unavailable: {exc}')
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), '--project', str(root),
                     '--components', component, '--agents', 'codex', '--apply', *extra],
                    capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('linked destination', (result.stderr + result.stdout).lower())
                self.assertFalse((root / 'AGENTS.md').exists())
                self.assertFalse((root / '.agent-kit/install-state.json').exists())
