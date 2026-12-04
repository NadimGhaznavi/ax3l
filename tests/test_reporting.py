"""HTTP integration check using the disposable test event database."""

from ax3l.interface.database.EventLogDb import EventLogDb

import os
import json
from threading import Thread
import unittest
from urllib.request import urlopen
from urllib.error import HTTPError
from uuid import uuid4
from unittest.mock import patch


class ClientDisconnectTests(unittest.TestCase):
    def test_startup_failure_closes_background_workers(self):
        from ax3l.server.ReportingServer import make_server

        with patch('ax3l.server.ReportingServer.ReportBackground') as background, \
                patch('ax3l.server.ReportingServer.ReportRenderer', side_effect=RuntimeError('Missing template')):
            with self.assertRaisesRegex(RuntimeError, 'Missing template'):
                make_server('127.0.0.1', 0)
            background.return_value.close.assert_called_once_with()

    def test_disconnect_during_response_headers_or_body(self):
        from io import BytesIO
        from unittest.mock import Mock
        from ax3l.server.ReportingServer import make_server

        server = make_server('127.0.0.1', 0)
        self.addCleanup(server.server_close)
        handler = server.RequestHandlerClass
        for path in ('/health', '/missing',
                     '/simulations/00000000-0000-0000-0000-000000000001'):
            for error in (BrokenPipeError, ConnectionResetError):
                for write in (1, 2):
                    with self.subTest(path=path, error=error, write=write):
                        request = Mock()
                        request.makefile.return_value = BytesIO(
                            f'GET {path} HTTP/1.0\r\n\r\n'.encode())
                        request.sendall.side_effect = [None] * (write - 1) + [error()]
                        with patch.object(handler, 'log_message'), patch(
                            'ax3l.interface.ReportHandler.logging.exception'
                        ) as traceback_log, patch(
                            'ax3l.interface.SnakeLab.SnakeLab.get_run_summary', return_value=None
                        ):
                            instance = handler(request, ('127.0.0.1', 1234), Mock())
                        self.assertTrue(instance.close_connection)
                        self.assertEqual(request.sendall.call_count, write)
                        traceback_log.assert_not_called()

    def test_unexpected_write_errors_propagate(self):
        from io import BytesIO
        from unittest.mock import Mock
        from ax3l.server.ReportingServer import make_server

        server = make_server('127.0.0.1', 0)
        self.addCleanup(server.server_close)
        handler = server.RequestHandlerClass
        for path in ('/health', '/missing'):
            with self.subTest(path=path):
                request = Mock()
                request.makefile.return_value = BytesIO(
                    f'GET {path} HTTP/1.0\r\n\r\n'.encode())
                request.sendall.side_effect = OSError('Unexpected write failure')
                with patch.object(handler, 'log_message'), self.assertRaisesRegex(
                    OSError, 'Unexpected write failure'
                ):
                    handler(request, ('127.0.0.1', 1234), Mock())


class CapturedOutputHttpTests(unittest.TestCase):
    def setUp(self):
        from datetime import datetime
        from ax3l.server.ReportingServer import make_server

        self.enterContext(patch('ax3l.server.ReportingServer.ReportBackground'))
        self.reports = self.enterContext(patch('ax3l.server.ReportingServer.Reports')).return_value
        self.payload = dict(choices=[], capture=dict(
            status='in_progress', received_chunks=0, last_chunk_at=None))
        self.event = dict(event_id=181, occurred_at=datetime.now(), category='LLM',
                          name='llm_response_captured', log_level='INFO', parameter='exploration',
                          content=json.dumps(self.payload))
        self.reports.event.side_effect = lambda event_id: self.event if event_id == 181 else None
        self.reports.events.side_effect = lambda: [self.event]
        self.reports.overview.side_effect = lambda: dict(
            experiment=dict(state=None, navigation=dict(previous_id=None, next_id=None, is_live=True)), current_run=None,
            show_reasoning=True,
            snake_lab_status='Idle', high_score=None, all_time_high_score=None,
            experiment_cycles=0, simulations_submitted=0, games_played=0, moves_made=0)
        server = make_server('127.0.0.1', 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.base_url = f'http://127.0.0.1:{server.server_port}'

    def get(self, path):
        with urlopen(self.base_url + path, timeout=5) as response:
            self.assertEqual(response.status, 200)
            return response.read().decode()

    def test_capture_opens_before_the_first_chunk_and_has_no_empty_reasoning_link(self):
        page = self.get('/events')
        self.assertIn('href="/events/181">Captured output (in progress)</a>', page)
        self.assertNotIn('href="/events/181/reason"', page)
        page = self.get('/events/181')
        self.assertIn('Captured output #181', page)
        self.assertIn('Waiting for output from the LLM.', page)
        self.assertIn('This output is incomplete.', page)

    def test_capture_and_reasoning_links_open_during_streaming_and_after_it_ends(self):
        self.payload['choices'] = [dict(message=dict(
            reasoning_content='Inspect <script>unsafe</script> output.', content='Partial reply.'))]
        for status in ('in_progress', 'interrupted', 'completed'):
            with self.subTest(status=status):
                self.payload['capture'].update(status=status, received_chunks=2,
                                               last_chunk_at='2026-11-28T06:32:54+00:00')
                self.event['content'] = json.dumps(self.payload)
                page = self.get('/events')
                self.assertIn('href="/events/181/reason">Reasoning</a>', page)
                page = self.get('/events/181')
                self.assertIn('Inspect &lt;script&gt;unsafe&lt;/script&gt; output.', page)
                self.assertIn('Partial reply.', page)
                self.assertIn(status.replace('_', ' '), page)
                for path in ('/events/181/reason', '/events/181/reason?preview=1'):
                    page = self.get(path)
                    self.assertIn('Inspect &lt;script&gt;unsafe&lt;/script&gt; output.', page)
                    self.assertNotIn('Partial reply.', page)
                    self.assertNotIn('<script>', page)
                    self.assertIn('href="/events/181">Back to captured output</a>', page)

    def test_main_page_links_to_an_independent_event_log(self):
        page = self.get('/')
        self.assertIn('<title>Ax3l Reports</title>', page)
        self.assertIn('href="/events">Ax3l Event Log</a>\n    </nav>', page)
        for marker in ('id="snake-lab-status"', 'id="experiment-status"',
                       'id="simulation-settings-title"', 'id="view-status-title"',
                       'id="refresh-interval"'):
            self.assertIn(marker, page)
        for marker in ('id="event-log-title"', 'id="category-filter"', 'Captured output (in progress)'):
            self.assertNotIn(marker, page)
        self.reports.events.assert_not_called()
        self.reports.overview.reset_mock()

        page = self.get('/events')
        self.assertIn('<h1 id="event-log-title">Ax3l Event Log</h1>', page)
        self.assertIn('href="/">Back to reports</a>', page)
        for marker in ('id="category-filter"', 'id="event-filter"',
                       'id="parameter-filter"', 'id="refresh-interval"'):
            self.assertIn(marker, page)
        for marker in ('id="snake-lab-status"', 'id="show-reasoning"', 'id="view-conversations"'):
            self.assertNotIn(marker, page)
        self.reports.overview.assert_not_called()

        self.reports.events.return_value = []
        self.reports.events.side_effect = None
        self.assertIn('No events logged yet.', self.get('/events'))

    def test_history_query_selects_saved_experiment_and_renders_navigation(self):
        previous, selected, following = (str(uuid4()) for _ in range(3))
        data = self.reports.overview()
        data['experiment']['navigation'] = dict(previous_id=previous, next_id=following, is_live=False)
        self.reports.overview.side_effect = lambda experiment_id=None: data if experiment_id == selected else None
        page = self.get('/?experiment=' + selected.upper())
        self.reports.overview.assert_called_with(selected)
        self.assertIn(f'href="/?experiment={previous}#view-status-title"', page)
        self.assertIn(f'href="/?experiment={following}#view-status-title"', page)
        self.assertIn('href="/#view-status-title" title="Return to the current experiment">Live</a>', page)
        self.assertIn('<span role="status">History</span>', page)
        with self.assertRaises(HTTPError) as caught:
            self.get('/?experiment=' + str(uuid4()))
        self.assertEqual(caught.exception.code, 404)

    def test_invalid_history_ids_are_rejected_before_querying(self):
        self.reports.overview.reset_mock()
        for query in ('experiment=', 'experiment=invalid',
                      'experiment=' + str(uuid4()) + '&experiment=' + str(uuid4())):
            with self.subTest(query=query), self.assertRaises(HTTPError) as caught:
                self.get('/?' + query)
            self.assertEqual(caught.exception.code, 400)
        self.reports.overview.assert_not_called()

    def test_other_event_categories_and_missing_events_remain_unavailable(self):
        for category, name in (('Conversation', 'llm_response_captured'),
                               ('LLM', 'llm_request_started'), ('Tool', 'tool_execution_failed')):
            self.event.update(category=category, name=name)
            for suffix in ('', '/reason'):
                with self.subTest(category=category, name=name, suffix=suffix):
                    with self.assertRaises(HTTPError) as caught:
                        self.get('/events/181' + suffix)
                    self.assertEqual(caught.exception.code, 404)
        with self.assertRaises(HTTPError) as caught:
            self.get('/events/0')
        self.assertEqual(caught.exception.code, 404)


class ExperimentStatusTests(unittest.TestCase):
    def test_all_time_score_includes_the_live_golden_when_reporting_totals_are_stale(self):
        from ax3l.server.ReportingServer import make_server

        self.enterContext(patch('ax3l.app.reporting.Reports.DbMgr')).return_value.query.return_value = []
        log = self.enterContext(patch('ax3l.app.reporting.Reports.EventLogDb')).return_value
        log.recent.return_value = []
        snake = self.enterContext(patch('ax3l.server.ReportingServer.SnakeLab')).return_value
        background = self.enterContext(patch('ax3l.server.ReportingServer.ReportBackground')).return_value
        background.animation_ready.return_value = False
        background.episode_totals.return_value = dict(games_played=4500, moves_made=1300208)
        server = make_server('127.0.0.1', 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        for cached, current, expected in ((34, 38, '38'), (38, 34, '38'), (None, 38, '38'),
                                          (None, 0, '0'), (0, 0, '0'), (38, None, '38'),
                                          (None, None, '—')):
            with self.subTest(cached=cached, current=current):
                background.status.return_value = dict(snake_lab_status='Idle', simulations_submitted=9,
                    experiment_cycles=8, all_time_high_score=cached)
                log.current_golden_config.return_value = dict(process_id=str(uuid4())) if current is not None else None
                snake.get_run_summary.return_value = dict(id=10, high_score=current, high_score_snapshot=None)
                with urlopen(f'http://127.0.0.1:{server.server_port}/') as response:
                    page = response.read().decode()
                self.assertIn(f'All-Time Highscore: {expected}', page)
                self.assertIn(f"Current Highscore: {current if current is not None else '—'}", page)


    def test_parameter_in_list_and_source_retained_in_detail(self):
        from datetime import datetime
        from pathlib import Path
        from jinja2 import Environment, FileSystemLoader, select_autoescape
        from ax3l.constants.DEventCategory import DEventCategory as Events
        from ax3l.constants.DLabel import FIELD_TO_LABEL_MAP

        templates = Environment(
            loader=FileSystemLoader(Path(__file__).parents[1] / 'ax3l/presentation/reporting/templates'),
            autoescape=select_autoescape(['html']))
        templates.globals['field_labels'] = FIELD_TO_LABEL_MAP
        for parameter in ('learning_rate', 'epsilon_pair', 'reward_pair', None, '<unsafe>'):
            with self.subTest(parameter=parameter):
                event = dict(event_id=123, occurred_at=datetime.now(), log_level='INFO',
                             category='Conversation', name='prompt_sent', source_name='GoldenConfig',
                             parameter=parameter, content='Choose a value.', prompt_text='Choose a value.')
                page = templates.get_template('events.html').render(
                    events=[event], high_score=None, all_time_high_score=None, show_reasoning=True,
                    experiment_cycles=0, simulations_submitted=0, games_played=0, moves_made=0,
                    experiment_totals=dict(elapsed='—', input_tokens=None, output_tokens=None),
                    experiment_sections=[], experiment_summary=dict(title='No active experiment',
                        phase='Waiting for initialization', seed=None, failures=None, simulation=None),
                    event_label=Events.label, event_choices={}, event_catalog={},
                    prompt_label='Prompt', simulation_events=Events.SnakeLab, request_timeout_seconds=10)
                self.assertIn('id="parameter-filter"', page)
                self.assertNotIn('source-filter', page)
                self.assertNotIn('GoldenConfig', page)
                expected = '&lt;unsafe&gt;' if parameter == '<unsafe>' else FIELD_TO_LABEL_MAP.get(parameter, parameter) or ''
                self.assertIn(f'class="parameter-column metadata" hidden>{expected}</td>', page)
                detail = templates.get_template('prompt.html').render(event=event, parts=[])
                self.assertIn('GoldenConfig', detail)
                self.assertIn(f'<td>{expected or "—"}</td>', detail)

    def test_prompt_detail_source_title_and_escaping(self):
        from ax3l.server.ReportingServer import make_server

        self.enterContext(patch('ax3l.app.reporting.Reports.DbMgr')).return_value.query.return_value = []
        log = self.enterContext(patch('ax3l.app.reporting.Reports.EventLogDb')).return_value
        server = make_server('127.0.0.1', 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for source, title in (("GoldenConfig", "Prompt (GoldenConfig): #123"),
                                  ("<script>", "Prompt (&lt;script&gt;): #123"),
                                  (None, "Prompt: #123")):
                log.get.return_value = {
                    'event_id': 123, 'name': 'prompt_sent', 'category': 'Conversation',
                    'source_name': source,
                    'content': json.dumps({'role': 'user', 'content': 'Choose a value.'}),
                }
                with urlopen(f'http://127.0.0.1:{server.server_port}/events/123') as response:
                    page = response.read().decode()
                self.assertIn(f'<h1>{title}</h1>', page)
                self.assertIn(f'<title>{title} · Ax3l</title>', page)
                self.assertNotIn('<script>', page)
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_status_counts_render_and_update(self):
        from ax3l.server.ReportingServer import make_server
        from ax3l.constants.DAx3l import DAx3l

        self.enterContext(patch('ax3l.app.reporting.Reports.DbMgr')).return_value.query.return_value = []
        log = self.enterContext(patch('ax3l.app.reporting.Reports.EventLogDb')).return_value
        log.recent.return_value = []
        snake = self.enterContext(patch('ax3l.server.ReportingServer.SnakeLab')).return_value
        snake.get_highscore_frames.return_value = None
        self.enterContext(patch('ax3l.app.reporting.ReportBackground.SnakeLab', return_value=snake))
        self.enterContext(patch('ax3l.app.reporting.ReportBackground.ReportBackground.episode_totals',
                               side_effect=lambda: snake.get_episode_totals()))
        self.enterContext(patch('ax3l.app.reporting.ReportBackground.ReportBackground.status',
            side_effect=lambda: dict(snake_lab_status='Idle',
                simulations_submitted=snake.get_num_sims(),
                all_time_high_score=snake.get_high_score(), experiment_cycles=log.experiment_cycles())))
        snake.is_simulation_running.return_value = False
        server = make_server('127.0.0.1', 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for submitted, cycles, score in ((0, 0, None), (17123, 3456, 60123)):
                snake.get_episode_totals.return_value = {"games_played": submitted * 10, "moves_made": submitted * 100}
                snake.get_num_sims.return_value = submitted
                snake.get_high_score.return_value = 999999
                run_id = '93d64bca-c3ae-404f-902d-804547a156e6'
                log.current_golden_config.return_value = {'process_id': run_id} if score is not None else None
                snake.get_run_summary.return_value = {'id': 123, 'high_score': score, 'high_score_snapshot': {
                    'board': {'grid_size': [4, 3], 'snake_head': [2, 1],
                              'snake_body': [[1, 1]], 'food': [3, 2]}}}
                log.experiment_cycles.return_value = cycles
                with urlopen(f'http://127.0.0.1:{server.server_port}/') as response:
                    page = response.read().decode()
                self.assertIn(f'Simulations Submitted: {submitted:,}', page)
                self.assertIn(f'Completed Experiments: {cycles:,}', page)
                self.assertIn(f'Games Played: {submitted * 10:,}', page)
                self.assertIn(f'Moves Made: {submitted * 100:,}', page)
                self.assertLess(page.index('Completed Experiments:'), page.index('Simulations Submitted:'))
                self.assertIn(f"Current Highscore: {format(score, ',') if score is not None else '—'}", page)
                self.assertIn('class="server-bar experiment-status"', page)
                self.assertIn(f'Version: {DAx3l.VERSION} ({DAx3l.CMDB_CODENAME})', page)
                self.assertNotIn('href="/experiment-status"', page)
                if score is not None:
                    snake.get_run_summary.assert_called_with(run_id)
                    self.assertIn('viewBox="0 0 128 96"', page)
                else:
                    self.assertIn('No saved board is available for the current configuration.', page)
                self.assertIn('All-Time Highscore: 999,999', page)
                self.assertIn("page.querySelector('#experiment-all-time-high-score').textContent", page)
                self.assertIn("page.querySelector('#current-board').childNodes", page)
                self.assertIn('href="/score-distribution">Score Distribution Histogram</a>', page)
                self.assertIn('href="/experiment-highscores">Experiment Highscores</a>', page)
                self.assertIn('href="/golden-configurations">Golden Configurations</a>', page)
                self.assertIn('href="/simulation-metrics">Simulation Metrics</a>', page)
                self.assertLess(page.index('>Golden Configurations</a>'),
                                page.index('>Simulation Metrics</a>'))
                self.assertLess(page.index('>Simulation Metrics</a>'),
                                page.index('>Ax3l Event Log</a>'))
                self.assertLess(page.index('>Experiment Highscores</a>'),
                                page.index('>Golden Configurations</a>'))
                self.assertLess(page.index('>Score Distribution Histogram</a>'),
                                page.index('>Experiment Highscores</a>'))
                for element in ('simulations-submitted', 'experiment-cycles', 'games-played', 'moves-made'):
                    self.assertIn(f"page.querySelector('#{element}').textContent", page)
            log.recent.assert_not_called()
        finally:
            server.shutdown()
            thread.join()
            server.server_close()


@unittest.skipUnless(os.environ.get("AX3L_TEST_DB") == "1", "requires disposable MariaDB test database")
class ReportingTests(unittest.TestCase):
    def test_log_page_refresh_and_escaping(self):
        self.assertEqual(os.environ["DB_NAME"], "ax3l_test")
        from ax3l.interface.database.DbMgr import DbMgr
        from ax3l.app.reporting.ReportBackground import ReportBackground
        from ax3l.server.ReportingServer import make_server
        import zmq

        simulation = self.enterContext(patch(
            "ax3l.server.ReportingServer.SnakeLab.is_simulation_running", return_value=False,
        ))
        high_score = self.enterContext(patch(
            "ax3l.server.ReportingServer.SnakeLab.get_high_score", return_value=55,
        ))
        self.enterContext(patch(
            "ax3l.server.ReportingServer.SnakeLab.get_num_sims", return_value=17,
        ))

        self.enterContext(patch(
            "ax3l.server.ReportingServer.SnakeLab.get_episode_totals",
            return_value={"games_played": 170, "moves_made": 1700},
        ))
        self.enterContext(patch(
            "ax3l.app.reporting.ReportBackground.ReportBackground.episode_totals",
            return_value={"games_played": 170, "moves_made": 1700},
        ))
        self.enterContext(patch(
            "ax3l.app.reporting.ReportBackground.ReportBackground.status",
            side_effect=lambda: dict(ReportBackground._load_status(),
                simulations_submitted=17, experiment_cycles=0,
                all_time_high_score=high_score.return_value),
        ))
        self.enterContext(patch(
            "ax3l.app.reporting.ReportBackground.ReportBackground.animation_ready", return_value=False,
        ))
        self.enterContext(patch(
            "ax3l.interface.database.EventLogDb.EventLogDb.current_golden_config",
            return_value={"process_id": str(uuid4())},
        ))
        self.enterContext(patch(
            "ax3l.server.ReportingServer.SnakeLab.get_run_summary",
            side_effect=lambda _: {"id": 1, "high_score": high_score.return_value},
        ))

        db = DbMgr()
        process_id = str(uuid4())
        self.addCleanup(db.close)
        self.addCleanup(db.execute, "DELETE FROM events WHERE process_id = %s", (process_id,))
        first = f"{process_id} <script>alert('test')</script>\nNext line"
        EventLogDb(db).log("report_test", "System", "INFO", first, process_id=process_id)
        server = make_server("127.0.0.1", 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            with urlopen(url) as response:
                page = response.read().decode()
                self.assertIn("Snake Lab Server: Idle", page)
                self.assertIn("Current Highscore: 55", page)
                self.assertLess(page.index('id="snake-lab-status"'), page.index('id="experiment-status"'))
                self.assertNotIn('id="event-log-title"', page)
                self.assertIn('href="/events">Ax3l Event Log</a>', page)
            with urlopen(url + "/events") as response:
                page = response.read().decode()
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertIn('<option value="0" selected>No Refresh</option>', page)
                self.assertNotIn("Refresh</button>", page)
                self.assertIn("&lt;script&gt;", page)
                self.assertNotIn("<script>alert('test')</script>", page)
                self.assertIn("Next line", page)
                self.assertNotIn('id="snake-lab-status"', page)
            second = f"{process_id} refreshed event"
            simulation.return_value = True
            high_score.return_value = 60
            EventLogDb(db).log("report_test", "System", "INFO", second, process_id=process_id)
            with urlopen(url + "/events") as response:
                page = response.read().decode()
                self.assertLess(page.index(second), page.index("&lt;script&gt;"))
            with urlopen(url) as response:
                page = response.read().decode()
                self.assertIn("Snake Lab Server: Running Simulation", page)
                self.assertIn("Current Highscore: 60", page)
            simulation.side_effect = zmq.Again()
            for _ in range(2):
                with urlopen(url) as response:
                    page = response.read().decode()
                    self.assertEqual(response.status, 200)
                    self.assertIn("Snake Lab Server: Service Unavailable", page)
                    self.assertIn("Current Highscore: 60", page)
                    self.assertIn('<option value="0" selected>No Refresh</option>', page)
                with urlopen(url + "/events") as response:
                    self.assertIn(second, response.read().decode())
            simulation.side_effect = None
            simulation.return_value = False
            with urlopen(url) as response:
                self.assertIn("Snake Lab Server: Idle", response.read().decode())
            for score, label in ((None, "—"), (0, "0")):
                high_score.return_value = score
                with urlopen(url) as response:
                    self.assertIn(f"Current Highscore: {label}", response.read().decode())
            with urlopen(url + "/health") as response:
                self.assertEqual(response.status, 200)

            reply_text = "Quiet <script>night</script>\nA tree's shade"
            payload = {
                "choices": [{"index": 0, "finish_reason": "stop", "message": {
                    "role": "assistant", "content": reply_text,
                }}],
                "model": "Qwen2.5-VL", "id": "chatcmpl-test",
                "usage": {"prompt_tokens": 24, "prompt_tokens_details": {"cached_tokens": 0}},
                "timings": {"predicted_ms": 946.36},
                "extra": {"flag": False, "empty": [], "missing": None},
            }
            event_id = EventLogDb(db).log("reply_received", "Conversation", "INFO", json.dumps(payload), process_id=process_id)
            with urlopen(url + "/events") as response:
                page = response.read().decode()
                self.assertIn(f'href="/events/{event_id}">Quiet &lt;script&gt;night&lt;/script&gt;', page)
                self.assertNotIn("chatcmpl-test", page)
            with urlopen(f"{url}/events/{event_id}") as response:
                page = response.read().decode()
                self.assertIn("Quiet &lt;script&gt;night&lt;/script&gt;", page)
                self.assertNotIn("<script>", page)
                for value in ("usage.prompt_tokens_details.cached_tokens", "timings.predicted_ms", "946.36", "chatcmpl-test", "choices[0].finish_reason", "extra.flag", "false", "extra.empty", "[]", "null"):
                    self.assertIn(value, page)
            png_url = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a4WQAAAAASUVORK5CYII="
            for caption in ("Per-episode loss <script>test</script>", "Golden versus latest loss"):
                prompt = {"role": "user", "content": [
                    {"type": "text", "text": caption},
                    {"type": "image_url", "image_url": {"url": png_url}},
                ]}
                prompt_id = EventLogDb(db).log("prompt_sent", "Conversation", "INFO", json.dumps(prompt),
                                   process_id=process_id, source_name="ComparisonPlot")
                with urlopen(url + "/events") as response:
                    page = response.read().decode()
                    self.assertIn(f'href="/events/{prompt_id}"', page)
                    self.assertNotIn(png_url, page)
                with urlopen(f"{url}/events/{prompt_id}") as response:
                    page = response.read().decode()
                self.assertIn(f'<img src="{png_url}"', page)
                self.assertIn(f'Prompt (ComparisonPlot): #{prompt_id}', page)
                self.assertNotIn('<script>test</script>', page)
                self.assertIn('href="/events">Back to event log</a>', page)
            text_id = EventLogDb(db).log("prompt_sent", "Conversation", "INFO",
                             json.dumps({"role": "user", "content": "Choose a learning rate."}), process_id=process_id)
            with urlopen(f"{url}/events/{text_id}") as response:
                page = response.read().decode()
                self.assertIn('Choose a learning rate.', page)
                self.assertNotIn('<img', page)
            with self.assertRaises(HTTPError) as error:
                urlopen(url + "/events/0")
            self.assertEqual(error.exception.code, 404)
        finally:
            server.shutdown()
            thread.join()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
