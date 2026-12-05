"""Verify golden selection, read-only access, rendering, and publication failure isolation."""

from contextlib import redirect_stderr
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from PIL import Image

from ax3l.app.reporting.GoldenGameExport import GoldenGameExport, GoldenGameUnavailable
from ax3l.interface.LiveExportStore import LiveExportStore
from ax3l.interface.SimulationGifStore import SimulationGifStore
from ax3l.server.ExportGoldenGame import main


class LiveExportStoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.store = LiveExportStore(self.root / 'public')

    def test_publish_readable_immutable_image_and_json_then_reuse_image(self):
        metadata = dict(schema_version=1, high_score=36, simulation_number=170)
        snapshot = self.store.publish(metadata, b'first game')
        self.assertEqual(snapshot['gif_url'], f'games/{sha256(b"first game").hexdigest()}.gif')
        game = self.store.directory / snapshot['gif_url']
        self.assertEqual(game.read_bytes(), b'first game')
        self.assertEqual(stat.S_IMODE(game.stat().st_mode), 0o644)
        pointer = self.store.directory / 'golden.json'
        self.assertEqual(stat.S_IMODE(pointer.stat().st_mode), 0o644)
        self.assertEqual(json.loads(pointer.read_text()), snapshot)
        self.assertNotIn('gif_url', metadata)
        modified = game.stat().st_mtime_ns
        self.store.publish({**metadata, 'high_score': 37}, b'first game')
        self.assertEqual(game.stat().st_mtime_ns, modified)

    def test_failure_preserves_previous_complete_snapshot_and_cleans_temporary_files(self):
        previous = self.store.publish(dict(high_score=36), b'previous game')
        original = (self.store.directory / 'golden.json').read_bytes()
        replace = Path.replace
        for failed_name in ('golden.json', f'{sha256(b"new game").hexdigest()}.gif'):
            with self.subTest(failed_name=failed_name):
                def fail_one_write(path, destination):
                    if destination.name == failed_name:
                        raise OSError('publication failed')
                    return replace(path, destination)

                # A prior JSON failure may leave an unreferenced immutable image.
                new_game = self.store.directory / 'games' / f'{sha256(b"new game").hexdigest()}.gif'
                new_game.unlink(missing_ok=True)
                with patch.object(Path, 'replace', fail_one_write):
                    with self.assertRaisesRegex(OSError, 'publication failed'):
                        self.store.publish(dict(high_score=40), b'new game')
                self.assertEqual((self.store.directory / 'golden.json').read_bytes(), original)
                self.assertEqual((self.store.directory / previous['gif_url']).read_bytes(), b'previous game')
                self.assertEqual(list(self.store.directory.rglob('*.tmp')), [])


class GoldenGameExportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.gifs = SimulationGifStore(self.root / 'cache', 7, 75)
        self.destination = LiveExportStore(self.root / 'public')
        self.db_factory = self.enterContext(patch('ax3l.app.reporting.GoldenGameExport.DbMgr'))
        self.db = self.db_factory.return_value
        self.events = self.enterContext(patch('ax3l.app.reporting.GoldenGameExport.EventLogDb')).return_value
        self.run_id = str(uuid4())
        self.events.current_golden_config.return_value = dict(process_id=self.run_id, reason='Private reasoning')
        self.snake = Mock()
        self.run = dict(id=170, run_id=self.run_id, high_score=1, completed_at=datetime(2026, 12, 5),
                        high_score_snapshot='Private source data', project_version='test')
        self.snake.get_run_summary.return_value = self.run
        self.exporter = GoldenGameExport(self.snake, self.gifs, self.destination, 75)

    def test_cached_golden_game_requires_no_control_request_or_database_write(self):
        self.gifs.save(self.run_id, b'existing GIF')
        snapshot = self.exporter.publish()
        self.db_factory.assert_called_once_with(initialize_event_tables=False)
        self.db.close.assert_called_once_with()
        self.db.execute.assert_not_called()
        self.snake.get_run_summary.assert_called_once_with(self.run_id)
        self.snake.get_highscore_frames.assert_not_called()
        self.assertEqual(set(snapshot), {'schema_version', 'run_id', 'simulation_number',
                                         'high_score', 'exported_at', 'gif_url'})
        self.assertEqual(snapshot['run_id'], self.run_id)
        self.assertEqual(snapshot['simulation_number'], 170)
        self.assertEqual(datetime.fromisoformat(snapshot['exported_at']).tzinfo, timezone.utc)
        self.assertEqual((self.destination.directory / snapshot['gif_url']).read_bytes(), b'existing GIF')

    def test_missing_cache_renders_captured_game_without_writing_reporting_cache(self):
        before = dict(grid_size=[3, 2], snake_head=[1, 0], snake_body=[[0, 0]],
                      food=[2, 0], direction=[1, 0], score=0)
        after = {**before, 'snake_head': [2, 0], 'snake_body': [[1, 0], [0, 0]],
                 'food': None, 'score': 1}
        self.snake.get_highscore_frames.return_value = [dict(board=before), dict(board=after)]
        snapshot = self.exporter.publish()
        self.snake.get_highscore_frames.assert_called_once_with(self.run_id)
        self.assertFalse(self.gifs.path(self.run_id).exists())
        with Image.open(BytesIO((self.destination.directory / snapshot['gif_url']).read_bytes())) as image:
            self.assertTrue(image.is_animated)
            self.assertEqual(image.info['loop'], 0)

    def test_unavailable_golden_result_or_capture_leaves_existing_publication(self):
        previous = self.destination.publish(dict(high_score=36), b'previous game')
        pointer = self.destination.directory / 'golden.json'
        original = pointer.read_bytes()
        for stage in ('no golden', 'no run', 'unfinished run', 'no score', 'no capture'):
            with self.subTest(stage=stage):
                self.events.current_golden_config.return_value = (
                    None if stage == 'no golden' else dict(process_id=self.run_id))
                self.snake.get_run_summary.return_value = (
                    None if stage == 'no run' else {**self.run,
                        'completed_at': None if stage == 'unfinished run' else self.run['completed_at'],
                        'high_score': None if stage == 'no score' else 1})
                self.snake.get_highscore_frames.return_value = None
                with self.assertRaises(GoldenGameUnavailable):
                    self.exporter.publish()
                self.assertEqual(pointer.read_bytes(), original)
                self.assertEqual((self.destination.directory / previous['gif_url']).read_bytes(), b'previous game')

    def test_database_failure_propagates_and_closes_connection(self):
        self.events.current_golden_config.side_effect = OSError('database unavailable')
        with self.assertRaisesRegex(OSError, 'database unavailable'):
            self.exporter.publish()
        self.db.close.assert_called_once_with()
        self.assertFalse(self.destination.directory.exists())

    def test_cache_permission_failure_does_not_trigger_regeneration(self):
        with patch.object(Path, 'read_bytes', side_effect=PermissionError('cache denied')):
            with self.assertRaisesRegex(PermissionError, 'cache denied'):
                self.exporter.publish()
        self.snake.get_highscore_frames.assert_not_called()
        self.assertFalse(self.destination.directory.exists())

    def test_cli_rejects_short_frame_duration_before_connecting(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            main(['--gif-duration-ms', '9'])
        self.assertEqual(error.exception.code, 2)
        self.db_factory.assert_not_called()


if __name__ == '__main__':
    unittest.main()
