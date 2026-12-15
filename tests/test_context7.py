import importlib.util
import json
import io
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('installer', Path(__file__).resolve().parents[1] / 'install.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class Context7Tests(unittest.TestCase):
    def invoke(self, root, *args):
        return installer.main(['--project', str(root), '--agents', 'all',
                               '--components', 'core,context7', *args])

    @unittest.skipIf(sys.version_info < (3, 11), 'the rerun merges existing Codex TOML (3.11+)')
    def test_mcp_configures_selected_hosts_without_subprocesses(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(installer, 'run') as run:
            root = Path(folder)
            self.assertEqual(self.invoke(root, '--apply'), 0)
            run.assert_not_called()
            self.assertIn('mcp_servers.context7', (root / '.codex/config.toml').read_text())
            for name, field in [('.mcp.json', 'url'), ('.gemini/settings.json', 'httpUrl'),
                                ('.agents/mcp_config.json', 'serverUrl')]:
                config = json.loads((root / name).read_text())
                self.assertEqual(config['mcpServers']['context7'][field], installer.CONTEXT7_URL)
            state = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(state['context7']['verification']['status'], 'not_checked')
            self.assertEqual(self.invoke(root, '--apply'), 0)

    def test_existing_settings_and_other_servers_survive(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.gemini').mkdir()
            path = root / '.gemini/settings.json'
            config = {'context': {'fileName': ['AGENTS.md']}, 'theme': 'custom',
                      'mcpServers': {'other': {'command': 'tool'}}}
            path.write_text(json.dumps(config))
            self.invoke(root, '--agents', 'gemini', '--apply')
            actual = json.loads(path.read_text())
            self.assertEqual(actual['theme'], 'custom')
            self.assertEqual(actual['mcpServers']['other'], {'command': 'tool'})
            self.assertFalse((root / '.codex').exists())

    def test_conflicting_server_stops_before_core_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / '.mcp.json'
            content = '{"mcpServers":{"context7":{"url":"https://other.invalid"}}}'
            path.write_text(content)
            with self.assertRaises(ValueError):
                self.invoke(root, '--apply')
            self.assertEqual(path.read_text(), content)
            self.assertFalse((root / 'AGENTS.md').exists())

    def test_preview_never_probes_or_writes(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(installer, 'probe_context7') as probe:
            root = Path(folder) / 'new'
            self.assertEqual(self.invoke(root, '--check-context7'), 0)
            probe.assert_not_called()
            self.assertFalse(root.exists())

    def test_failed_probe_recorded_and_returns_failure(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(
                installer, 'probe_context7', return_value={'status': 'failed', 'reason': 'timeout'}):
            root = Path(folder)
            self.assertEqual(self.invoke(root, '--apply', '--check-context7'), 1)
            state = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(state['context7']['verification']['status'], 'failed')

    @unittest.skipIf(sys.version_info < (3, 11), 'merging existing Codex TOML needs tomllib (3.11+)')
    def test_existing_codex_config_preserves_comments(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.codex').mkdir()
            path = root / '.codex/config.toml'
            original = '# Keep this comment\nmodel = "example"\n'
            path.write_text(original)
            self.invoke(root, '--agents', 'codex', '--apply')
            self.assertTrue(path.read_text().startswith(original))
            self.invoke(root, '--agents', 'codex', '--apply')
            self.assertEqual(path.read_text().count('[mcp_servers.context7]'), 1)

    def test_cli_mode_installs_local_package_without_mcp_files(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(installer.shutil, 'which', return_value='tool'), \
                patch.object(installer, 'run', side_effect=lambda args, **kw:
                             'v22.0.0' if args == ['node', '--version'] else None) as run:
            root = Path(folder)
            self.assertEqual(self.invoke(root, '--apply', '--context7-mode', 'cli'), 0)
            self.assertFalse((root / '.mcp.json').exists())
            self.assertFalse((root / '.codex/config.toml').exists())
            self.assertTrue(any('ctx7@' in str(call) for call in run.call_args_list))
            state = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(state['context7']['mode'], 'cli')

    def test_malformed_config_fails_before_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.mcp.json').write_text('{invalid')
            with self.assertRaises(ValueError):
                self.invoke(root, '--apply')
            self.assertFalse((root / 'AGENTS.md').exists())

    def test_probe_checks_tool_listing_json_and_sse(self):
        for sse in (False, True):
            with self.subTest(sse=sse):
                calls = []
                def respond(request, **kwargs):
                    body = json.loads(request.data)
                    calls.append(body)
                    self.assertNotIn('Authorization', request.headers)
                    if body['method'] == 'notifications/initialized':
                        result = {}
                    elif body['method'] == 'initialize':
                        result = {'protocolVersion': '2025-03-26'}
                    else:
                        result = {'tools': [{'name': 'resolve-library-id'}, {'name': 'query-docs'}]}
                    content = json.dumps({'jsonrpc': '2.0', 'id': body.get('id'), 'result': result})
                    response = io.BytesIO((('data: ' + content + '\n\n') if sse else content).encode())
                    response.headers = {'Content-Type': 'text/event-stream' if sse else 'application/json'}
                    return response
                with patch.object(installer.urllib.request, 'urlopen', side_effect=respond):
                    self.assertEqual(installer.probe_context7()['status'], 'reachable')
                self.assertEqual([c['method'] for c in calls],
                                 ['initialize', 'notifications/initialized', 'tools/list'])

    def test_probe_network_failure_is_not_success(self):
        with patch.object(installer.urllib.request, 'urlopen', side_effect=TimeoutError):
            self.assertEqual(installer.probe_context7()['status'], 'failed')


if __name__ == '__main__':
    unittest.main()

class StateRecoveryRegressionTests(unittest.TestCase):
    def invoke(self, root, *args):
        return installer.main(['--project', str(root), '--agents', 'all',
                               '--components', 'core,context7', *args])

    def test_failed_cli_rerun_preserves_last_success_and_records_latest_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def successful_run(args, **kwargs):
                if args == ['node', '--version']:
                    return 'v22.0.0'
                return None

            with patch.object(installer.shutil, 'which', return_value='tool'), \
                    patch.object(installer, 'run', side_effect=successful_run):
                self.assertEqual(self.invoke(root, '--context7-mode', 'cli', '--apply'), 0)

            first = json.loads((root / '.agent-kit/install-state.json').read_text())
            first_success = first['context7']['last_success']
            first_attempt_id = first['context7']['last_attempt']['id']
            self.assertEqual(first['context7']['last_attempt']['status'], 'success')

            def failed_run(args, **kwargs):
                if args == ['node', '--version']:
                    return 'v22.0.0'
                raise subprocess.CalledProcessError(1, args)

            with patch.object(installer.shutil, 'which', return_value='tool'), \
                    patch.object(installer, 'run', side_effect=failed_run):
                with self.assertRaises(subprocess.CalledProcessError):
                    self.invoke(root, '--context7-mode', 'cli', '--apply')

            second = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(second['context7']['last_attempt']['status'], 'failed')
            self.assertNotEqual(second['context7']['last_attempt']['id'], first_attempt_id)
            self.assertEqual(second['context7']['last_attempt']['error_type'], 'CalledProcessError')
            self.assertEqual(second['context7']['last_success'], first_success)

    def test_state_write_failure_does_not_claim_component_success(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def successful_run(args, **kwargs):
                if args == ['node', '--version']:
                    return 'v22.0.0'
                return None

            real_write_state = installer.write_state
            calls = {'count': 0}

            def fail_final_state_write(path, state):
                calls['count'] += 1
                # Writes: 1 core template record, 2 in-progress marker, 3 post-success record.
                if calls['count'] == 3:
                    raise OSError('simulated state write failure')
                return real_write_state(path, state)

            with patch.object(installer.shutil, 'which', return_value='tool'), \
                    patch.object(installer, 'run', side_effect=successful_run), \
                    patch.object(installer, 'write_state', side_effect=fail_final_state_write):
                with self.assertRaises(OSError):
                    self.invoke(root, '--context7-mode', 'cli', '--apply')

            state = json.loads((root / '.agent-kit/install-state.json').read_text())
            self.assertEqual(state['context7']['last_attempt']['status'], 'state_persistence_failed')
            self.assertTrue(state['context7']['last_attempt']['persistence_failure'])
            self.assertIn('last_success', state['context7'])
