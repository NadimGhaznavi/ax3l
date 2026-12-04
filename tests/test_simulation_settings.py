"""Verify the shared reasoning setting, report control, and model-visible prompts."""

import json
import os
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ax3l.entities.ExperimentView import VIEWS
from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.SimulationSettingsDb import SimulationSettingsDb
from ax3l.presentation.ViewPrompts import ViewPrompts
from ax3l.server.ReportingServer import make_server
from experiment_fixture import ExperimentFixture
from test_view_experiments import prompt_text


INSTRUCTION = 'Do not show your reasoning, just submit your results using the appropriate tool.'


class ReasoningPromptTests(unittest.TestCase):
    def test_setting_only_appends_the_requested_instruction_for_every_prompt(self):
        context = dict(
            previous_hypothesis='Previous hypothesis.', previous_values={},
            previous_observations='Previous observations.',
            rejected_hypothesis='Rejected hypothesis.', rejected_values={},
            reference_episodes=[], latest_episodes=[], reference_high_score=9, latest_high_score=33,
            parameters={}, other_parameters={}, historical_simulation_data={},
        )
        with patch('ax3l.presentation.ViewPrompts.run_comparison_image', return_value='image'):
            prompts = ViewPrompts()
            for view in VIEWS.values():
                cases = [(prompts.render, dict(no_history=no_history, **flags))
                         for no_history in (True, False)
                         for flags in ({}, dict(duplicate=True), dict(invalid=True))]
                cases.append((prompts.render_evaluation, {}))
                for render, options in cases:
                    with self.subTest(view=view.name, render=render.__name__, options=options):
                        original = render(view, context, **options)
                        enabled = render(view, context, show_reasoning=True, **options)
                        disabled = render(view, context, show_reasoning=False, **options)
                        self.assertEqual(enabled, original)
                        self.assertNotIn(INSTRUCTION, original[0]['text'])
                        self.assertEqual(disabled[0]['text'], original[0]['text'].rstrip() +
                                         '\n\n' + INSTRUCTION + '\n')
                        self.assertEqual(disabled[1:], original[1:])


class ReasoningLoopTests(ExperimentFixture):
    def test_each_selection_and_evaluation_reads_the_current_setting(self):
        self.settings.show_reasoning.side_effect = (False, True, True, False)
        self.loop().run(cycles=2)
        self.assertEqual([INSTRUCTION in prompt_text(request) for request in self.model.requests],
                         [True, False, False, True])
        self.assertEqual(self.settings.show_reasoning.call_count, 4)


class SimulationSettingsHttpTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch('ax3l.server.ReportingServer.ReportBackground'))
        self.reports = self.enterContext(patch('ax3l.server.ReportingServer.Reports')).return_value
        self.reports.overview.return_value = dict(
            experiment=dict(state=None, navigation=dict(previous_id=None, next_id=None, is_live=True)),
            current_run=None, show_reasoning=True,
            snake_lab_status='Idle', high_score=None, all_time_high_score=None,
            experiment_cycles=0, simulations_submitted=0, games_played=0, moves_made=0,
        )
        server = make_server('127.0.0.1', 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.url = f'http://127.0.0.1:{server.server_port}'

    def post(self, body, *, path='/simulation-settings', content_type='application/json'):
        return urlopen(Request(self.url + path, data=body, method='POST',
                               headers={'Content-Type': content_type}), timeout=5)

    def test_section_order_and_toggle_reflect_the_saved_setting(self):
        for enabled in (True, False):
            with self.subTest(enabled=enabled):
                self.reports.overview.return_value['show_reasoning'] = enabled
                with urlopen(self.url, timeout=5) as response:
                    page = response.read().decode()
                self.assertLess(page.index('>Current Experiment</h2>'),
                                page.index('>Simulation Settings</h2>'))
                self.assertLess(page.index('>Simulation Settings</h2>'),
                                page.index('>Experiment Status</h2>'))
                self.assertIn('id="show-reasoning" type="checkbox" role="switch"' +
                              (' checked' if enabled else '') + '>', page)
                self.assertIn('<span>Show reasoning</span>', page)

    def test_toggle_saves_explicit_booleans(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                body = json.dumps(dict(show_reasoning=enabled)).encode()
                with self.post(body) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')
                    self.assertEqual(json.load(response), dict(show_reasoning=enabled))
                self.reports.set_show_reasoning.assert_called_with(enabled)

    def test_invalid_settings_do_not_write(self):
        for body in (b'{}', b'[]', b'null', b'{', b'\xff', b'', b'x' * 1025,
                     b'{"show_reasoning": 0}', b'{"show_reasoning": "false"}',
                     b'{"show_reasoning": null}', b'{"show_reasoning": false, "extra": 1}'):
            with self.subTest(body=body[:50]):
                with self.assertRaises(HTTPError) as caught:
                    self.post(body)
                self.assertEqual(caught.exception.code, 400)
        for path, content_type, expected in (
                ('/missing', 'application/json', 404),
                ('/simulation-settings', 'text/plain', 415)):
            with self.subTest(path=path, content_type=content_type):
                with self.assertRaises(HTTPError) as caught:
                    self.post(b'{"show_reasoning": false}', path=path, content_type=content_type)
                self.assertEqual(caught.exception.code, expected)
        self.reports.set_show_reasoning.assert_not_called()

    def test_database_failure_is_reported_as_unsaved(self):
        self.reports.set_show_reasoning.side_effect = RuntimeError('Database unavailable')
        with patch('ax3l.interface.ReportHandler.logging.exception'), self.assertRaises(HTTPError) as caught:
            self.post(b'{"show_reasoning": false}')
        self.assertEqual(caught.exception.code, 500)


@unittest.skipUnless(os.environ.get('AX3L_TEST_DB') == '1', 'requires disposable MariaDB test database')
class SimulationSettingsDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.assertEqual(os.environ['DB_NAME'], 'ax3l_test')
        self.db = DbMgr()
        self.addCleanup(self.db.close)
        self.addCleanup(self.db.execute, "DELETE FROM events WHERE name = 'simulation_settings_updated'")

    def test_default_and_saved_values_are_shared_across_connections(self):
        self.assertTrue(SimulationSettingsDb(self.db).show_reasoning())
        for enabled in (False, True, False):
            SimulationSettingsDb(self.db).set_show_reasoning(enabled)
            reader = DbMgr(initialize_event_tables=False)
            try:
                self.assertIs(SimulationSettingsDb(reader).show_reasoning(), enabled)
            finally:
                reader.close()

    def test_failed_write_rolls_back_without_changing_the_setting(self):
        settings = SimulationSettingsDb(self.db)
        settings.set_show_reasoning(False)
        execute = self.db.execute

        def fail_message(sql, params=None):
            if 'INSERT INTO event_messages' in sql:
                raise RuntimeError('Message write failed')
            return execute(sql, params)

        with patch.object(self.db, 'execute', side_effect=fail_message), self.assertRaises(RuntimeError):
            settings.set_show_reasoning(True)
        self.assertFalse(settings.show_reasoning())
        self.assertEqual(self.db.query("SELECT COUNT(*) AS n FROM events WHERE name = %s",
                                       ('simulation_settings_updated',))[0]['n'], 1)
