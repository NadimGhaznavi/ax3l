"""Exercise seed-increment commands without touching installed services or data."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from ax3l.server.IncrementSeed import main


ROOT = Path(__file__).resolve().parents[1]


class IncrementSeedScriptTests(unittest.TestCase):
    def run_script(self, *arguments, installed=True, euid=0, exit_code=0):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            installation = directory / 'application'
            interpreter = installation / '.venv/bin/python'
            interpreter.parent.mkdir(parents=True)
            interpreter.write_text('''#!/bin/sh
printf '%s\\n' "$PWD" "$*" "$DB_NAME" "$DB_PASSWORD" > "$TEST_CALLS"
exit "$TEST_EXIT"
''')
            interpreter.chmod(0o755)
            module = installation / 'ax3l/server/IncrementSeed.py'
            module.parent.mkdir(parents=True)
            if installed:
                module.touch()
            sentinel = directory / 'credentials-executed'
            password = f'$(touch {sentinel})'
            credentials = directory / 'database.env'
            credentials.write_text(f'DB_NAME=ax3l_test\nDB_PASSWORD={password}\n')
            helper = directory / 'increment-seed.sh'
            helper.write_text((ROOT / 'scripts/increment-seed.sh').read_text()
                              .replace('$EUID', str(euid))
                              .replace('/opt/prod/ax3l', str(installation))
                              .replace('/etc/ax3l/database.env', str(credentials)))
            calls = directory / 'calls'
            result = subprocess.run(['bash', str(helper), *arguments], capture_output=True,
                                    text=True, timeout=10, env=dict(os.environ,
                                    TEST_CALLS=str(calls), TEST_EXIT=str(exit_code)))
            return result, calls.read_text().splitlines() if calls.exists() else [], \
                str(installation), password, sentinel.exists()

    def test_queues_using_installed_application_and_literal_credentials(self):
        result, calls, installation, password, executed = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [installation, '-B -m ax3l.server.IncrementSeed', 'ax3l_test', password])
        self.assertFalse(executed)

    def test_failed_request_is_reported_as_failure(self):
        result, calls, *_ = self.run_script(exit_code=1)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(calls)

    def test_help_invalid_arguments_and_missing_installation_do_not_queue(self):
        cases = [(('--help',), True, 1000, 0), (('--unknown',), True, 0, 2),
                 ((), True, 1000, 1), ((), False, 0, 1)]
        for arguments, installed, euid, status in cases:
            with self.subTest(arguments=arguments, installed=installed, euid=euid):
                result, calls, *_ = self.run_script(*arguments, installed=installed, euid=euid)
                self.assertEqual(result.returncode, status)
                self.assertEqual(calls, [])


class IncrementSeedCommandTests(unittest.TestCase):
    def test_database_is_closed_when_queueing_fails(self):
        db = Mock()
        with patch('sys.argv', ['increment-seed']), \
                patch('ax3l.server.IncrementSeed.DbMgr', return_value=db), \
                patch('ax3l.server.IncrementSeed.ExperimentDb') as store:
            store.return_value.request_seed_rotation.side_effect = RuntimeError('Write failed')
            with self.assertRaisesRegex(RuntimeError, 'Write failed'):
                main()
        db.close.assert_called_once()
