"""Exercise independent publication, record semantics, and failure isolation."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from ax3l.activity.LiveCharts import histogram
from ax3l.app.reporting.LiveDashboardExport import LiveDashboardExport
from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.LiveDashboardDb import LiveDashboardDb
from ax3l.interface.LiveExportStore import LiveExportStore
from ax3l.interface.LivePublication import LivePublication
from ax3l.interface.SimulationGifStore import SimulationGifStore
from ax3l.presentation.reporting.SimulationAnimation import SimulationAnimation
from ax3l.server.PublishLive import main
from experiment_fixture import ExperimentFixture


class PublicationTests(unittest.TestCase):
    def test_request_never_waits_and_discards_overlap_then_reaps_finished_child(self):
        with patch('ax3l.interface.LivePublication.subprocess.Popen') as launch:
            process = launch.return_value
            process.poll.return_value = None
            publisher = LivePublication()
            publisher.request()
            publisher.request()
            launch.assert_called_once_with(
                [sys.executable, '-B', '-m', 'ax3l.server.PublishLive'],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            process.wait.assert_not_called()
            process.communicate.assert_not_called()
            process.poll.return_value = 1
            publisher.request()
            self.assertEqual(launch.call_count, 2)

    def test_launch_failure_is_silent(self):
        with patch('ax3l.interface.LivePublication.subprocess.Popen', side_effect=OSError('unavailable')):
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                LivePublication().request()
            self.assertEqual(out.getvalue() + err.getvalue(), '')

    def test_manual_and_automatic_lock_rejects_another_process_and_releases_on_failure(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        store = LiveExportStore(root)
        script = '''from pathlib import Path
import sys
from ax3l.interface.LiveExportStore import LiveExportStore
with LiveExportStore(Path(sys.argv[1])).publication() as acquired:
    sys.exit(0 if acquired else 1)
'''
        with self.assertRaisesRegex(RuntimeError, 'failed'):
            with store.publication() as acquired:
                self.assertTrue(acquired)
                result = subprocess.run([sys.executable, '-c', script, str(root)], timeout=5)
                self.assertEqual(result.returncode, 1)
                raise RuntimeError('failed')
        result = subprocess.run([sys.executable, '-c', script, str(root)], timeout=5)
        self.assertEqual(result.returncode, 0)

    def test_command_is_silent_on_failure_and_rejects_overlap_before_data_access(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        with patch('ax3l.server.PublishLive.LiveDashboardExport') as exporter:
            with LiveExportStore(root).publication():
                self.assertEqual(main(['--output-dir', str(root)]), 1)
                exporter.assert_not_called()
            exporter.return_value.publish.side_effect = RuntimeError('bad export')
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                self.assertEqual(main(['--output-dir', str(root)]), 1)
            self.assertEqual(out.getvalue() + err.getvalue(), '')
            exporter.return_value.publish.side_effect = None
            self.assertEqual(main(['--output-dir', str(root)]), 0)


class CompletionHookTests(ExperimentFixture):
    def test_publishes_after_saved_baseline_and_comparison(self):
        phases = []
        loop = self.loop()

        def publish():
            state = self.store.load()
            phases.append(state.phase)
            self.assertEqual(state.latest_run_id, state.run_id)
            if not state.baseline:
                self.assertEqual(self.event_count('configuration_compared'), 1)

        loop.run(cycles=1, publish=publish)
        self.assertEqual(phases, ['completed', 'evaluating'])
        self.assertEqual(self.event_count('simulation_completed'), 2)
        self.assertEqual(self.event_count('configuration_compared'), 1)


class DashboardExportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.destination = LiveExportStore(self.root / 'public')
        self.destination.directory.mkdir()
        self.gifs = SimulationGifStore(self.root / 'cache', SimulationAnimation.VERSION, 75)
        self.db = self.enterContext(patch('ax3l.app.reporting.LiveDashboardExport.DbMgr')).return_value
        self.data = self.enterContext(patch('ax3l.app.reporting.LiveDashboardExport.LiveDashboardDb')).return_value
        self.events = self.enterContext(patch('ax3l.app.reporting.LiveDashboardExport.EventLogDb')).return_value
        self.refresh = self.enterContext(patch('ax3l.app.reporting.LiveDashboardExport.ReportingRefresh')).return_value
        self.refresh.refresh.return_value = dict(games_played=2000, moves_made=9000,
            all_time_high_score=50, simulations_submitted=8, experiment_cycles=6)
        self.records = [dict(id=i, run_id=str(uuid4()), high_score=score,
                             completed_at=datetime(2026, 12, 5, 12, i))
                        for i, score in ((1, 0), (3, 50))]
        self.data.record_runs.return_value = self.records
        self.data.current_high_score.return_value = 30
        self.data.scores.return_value = {1: 0, 2: 0, 3: 50, 4: 30, 8: None}
        self.events.current_golden_config.return_value = dict(process_id='current-seed')
        self.events.experiment_highscores.return_value = [
            dict(simulations=i, score=score, seed=seed, run_id=str(i), reason='Accepted', matched=False)
            for i, score, seed in ((1, 0, 1), (3, 50, 1), (4, 30, 2))]
        self.snake = Mock()
        self.snake.get_config.return_value = {'seed': 1, 'unsafe': '<script>alert(1)</script>'}
        for record in self.records:
            self.gifs.save(record['run_id'], f"GIF-{record['id']}".encode())
        self.exporter = LiveDashboardExport(self.snake, self.gifs, self.destination, 75)

    def test_snapshot_selects_all_time_game_and_exports_public_links_and_reuses_assets(self):
        snapshot = self.exporter.publish()
        self.assertEqual(self.db.execute.call_count, 0)
        self.db.close.assert_called_once()
        self.refresh.refresh.assert_called_once_with(initialize=True)
        self.assertEqual(snapshot['stats']['high_score'], 30)
        self.assertEqual(snapshot['stats']['all_time_high_score'], 50)
        self.assertEqual(snapshot['best_game']['simulation_number'], 3)
        self.assertEqual([row['simulation_number'] for row in snapshot['records']], [3, 1])
        self.snake.get_highscore_frames.assert_not_called()
        self.assertEqual(self.snake.get_config.call_count, 2)
        for row in snapshot['records']:
            for field in ('gif_url', 'config_url', 'simulation_url'):
                self.assertTrue((self.destination.directory / row[field]).is_file())
            config = (self.destination.directory / row['config_url']).read_text()
            self.assertIn('&lt;script&gt;', config)
            self.assertNotIn('<script>', config)
            game = (self.destination.directory / row['simulation_url']).read_text()
            self.assertIn('../' + row['gif_url'], game)
            self.assertIn('../' + row['config_url'], game)
        files = {path: path.stat().st_mtime_ns for path in self.destination.directory.rglob('*') if path.is_file()}
        self.exporter.publish()
        self.assertEqual(self.snake.get_config.call_count, 2)
        for path, modified in files.items():
            if path.name != 'dashboard.json':
                self.assertEqual(path.stat().st_mtime_ns, modified)

    def test_missing_cache_renders_once_without_writing_reporting_cache(self):
        record = self.records[-1]
        self.gifs.path(record['run_id']).unlink()
        frames = [dict(board=dict(grid_size=[3, 2], snake_head=[1, 0], snake_body=[[0, 0]],
                                  food=[2, 0], direction=[1, 0], score=0))]
        self.snake.get_highscore_frames.return_value = frames
        with patch('ax3l.app.reporting.LiveDashboardExport.SimulationAnimation.render',
                   return_value=b'new GIF') as render:
            snapshot = self.exporter.publish()
            render.assert_called_once_with(frames, 75, simulation_id=3)
        self.assertFalse(self.gifs.path(record['run_id']).exists())
        self.assertEqual((self.destination.directory / snapshot['best_game']['gif_url']).read_bytes(), b'new GIF')

    def test_rendering_failure_preserves_previous_pointer_and_assets(self):
        previous = self.exporter.publish()
        pointer = self.destination.directory / 'dashboard.json'
        original = pointer.read_bytes()
        new = dict(id=9, run_id=str(uuid4()), high_score=60, completed_at=datetime(2026, 12, 5, 13))
        self.data.record_runs.return_value = self.records + [new]
        self.snake.get_highscore_frames.return_value = None
        with self.assertRaisesRegex(RuntimeError, 'no captured game'):
            self.exporter.publish()
        self.assertEqual(pointer.read_bytes(), original)
        self.assertTrue((self.destination.directory / previous['best_game']['gif_url']).is_file())

    def test_pointer_replacement_failure_keeps_previous_snapshot(self):
        self.exporter.publish()
        pointer = self.destination.directory / 'dashboard.json'
        original = pointer.read_bytes()
        replace = Path.replace

        def fail_pointer(path, destination):
            if destination == pointer:
                raise OSError('disk failure')
            return replace(path, destination)

        with patch.object(Path, 'replace', fail_pointer):
            with self.assertRaisesRegex(OSError, 'disk failure'):
                self.exporter.publish()
        self.assertEqual(pointer.read_bytes(), original)
        self.assertEqual(list(self.destination.directory.rglob('*.tmp')), [])

    def test_missing_record_configuration_preserves_previous_snapshot(self):
        self.exporter.publish()
        pointer = self.destination.directory / 'dashboard.json'
        original = pointer.read_bytes()
        new = dict(id=9, run_id=str(uuid4()), high_score=60, completed_at=datetime(2026, 12, 5, 13))
        self.data.record_runs.return_value = self.records + [new]
        self.gifs.save(new['run_id'], b'new GIF')
        self.snake.get_config.return_value = None
        with self.assertRaisesRegex(RuntimeError, 'no saved configuration'):
            self.exporter.publish()
        self.assertEqual(pointer.read_bytes(), original)

    def test_empty_history_can_publish_without_control_service(self):
        self.data.record_runs.return_value = []
        self.data.scores.return_value = {}
        self.events.current_golden_config.return_value = None
        self.events.experiment_highscores.return_value = []
        snapshot = self.exporter.publish()
        self.assertIsNone(snapshot['best_game'])
        self.assertIsNone(snapshot['stats']['all_time_high_score'])
        self.assertIsNone(snapshot['stats']['high_score'])
        self.snake.get_config.assert_not_called()
        self.snake.get_highscore_frames.assert_not_called()
        plots = json.loads((self.destination.directory / snapshot['plots_url']).read_text())
        self.assertIsNone(plots['highscores'])

    def test_histogram_keeps_ten_recent_frames_and_counts_earlier_scores(self):
        figure = histogram({1: 0, 600: 1, 601: 1, 700: None, 1500: 0})
        frames = figure['frames']
        self.assertEqual([frame['layout']['title']['text'] for frame in frames],
                         [f'Simulations #1–{last}' for last in range(600, 1500, 100)]
                         + ['All simulations #1–1500'])
        self.assertEqual(frames[0]['data'][0]['y'], [1, 1])
        self.assertEqual(frames[1]['data'][0]['y'], [1, 2])
        self.assertEqual(frames[-1]['data'][0]['y'], [2, 2])

    def test_histogram_has_cumulative_frames_fixed_axes_and_excludes_unscored_runs(self):
        figure = histogram({1: 0, 20: 2, 50: None, 101: 2})
        self.assertEqual([frame['layout']['title']['text'] for frame in figure['frames']],
                         ['Before simulation #1', 'Simulations #1–50', 'Simulations #1–100',
                          'All simulations #1–101'])
        self.assertEqual(figure['data'][0]['x'], [0, 1, 2])
        self.assertEqual(figure['data'][0]['y'], [1, 0, 2])
        self.assertEqual(figure['frames'][1]['data'][0]['y'], [1, 0, 1])
        self.assertEqual(figure['layout']['xaxis']['range'], [-.5, 2.5])
        self.assertGreater(figure['layout']['yaxis']['range'][1], 2)


@unittest.skipUnless(os.environ.get('AX3L_TEST_DB') == '1', 'requires disposable MariaDB test database')
class DashboardDatabaseTests(unittest.TestCase):
    def test_record_history_uses_completion_order_excludes_ties_and_failed_runs_across_seeds(self):
        db = DbMgr(initialize_event_tables=False)
        self.addCleanup(db.close)
        db.execute('''CREATE TEMPORARY TABLE snakelab.simulation_runs (
            id INT PRIMARY KEY, run_id CHAR(36), high_score INT,
            status VARCHAR(20), completed_at DATETIME)''')
        rows = [(1, 0, 'completed', 1), (2, 0, 'completed', 2),
                (3, 50, 'completed', 3), (4, 30, 'completed', 4),
                (5, 50, 'completed', 5), (6, 60, 'completed', 8),
                (7, 55, 'completed', 6), (8, 99, 'failed', 7),
                (9, 100, 'running', None), (10, None, 'completed', 9)]
        for number, score, status, minute in rows:
            db.execute('INSERT INTO snakelab.simulation_runs VALUES (%s, %s, %s, %s, %s)',
                       (number, str(uuid4()), score, status,
                        datetime(2026, 12, 5, 12, minute) if minute else None))
        records = LiveDashboardDb(db).record_runs()
        self.assertEqual([(row['id'], row['high_score']) for row in records],
                         [(1, 0), (3, 50), (7, 55), (6, 60)])
        data = LiveDashboardDb(db)
        self.assertEqual(data.current_high_score(records[-1]['run_id']), 60)
        self.assertIsNone(data.current_high_score(str(uuid4())))
        self.assertEqual(len(data.scores()), 10)
