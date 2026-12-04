"""Check cumulative GIF frames, encoded frames, shared scales, and HTTP rendering."""
from io import BytesIO
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from ax3l.activity.ScoreDistribution import distribution, distribution_frames, render_distribution, PLOT


class ScoreDistributionTests(unittest.TestCase):
    def test_refresh_allows_full_gif_playback_including_gaps_and_partial_blocks(self):
        from base64 import b64decode
        for scores in ({}, {1: None}, {1: 0}, {2: 4, 1351: 9}):
            with self.subTest(scores=scores):
                snapshot = distribution(scores)
                with Image.open(BytesIO(b64decode(snapshot['animation']))) as gif:
                    playback_ms = 0
                    for frame in range(gif.n_frames):
                        gif.seek(frame)
                        playback_ms += gif.info['duration']
                self.assertEqual(snapshot['refresh_seconds'], max(60, playback_ms // 1000))

    def test_2054_simulations_have_41_cumulative_checkpoints_and_all_runs(self):
        scores = {number: number % 20 for number in range(1, 2055)}
        frames = distribution_frames(scores)
        self.assertEqual(len(frames), 43)
        self.assertEqual(frames[0], ('Before simulation #1', []))
        self.assertEqual(frames[1][0], 'Simulations #1–50')
        self.assertEqual(frames[2][0], 'Simulations #1–100')
        self.assertEqual(frames[-2][0], 'Simulations #1–2050')
        self.assertEqual(frames[-1][0], 'All simulations #1–2054')
        self.assertEqual([len(values) for _, values in frames[1:-1]], list(range(50, 2051, 50)))
        for index, (_, values) in enumerate(frames[1:-1], 1):
            self.assertEqual(values, [scores[number] for number in range(1, index * 50 + 1)])
        self.assertEqual(len(frames[-1][1]), 2054)
        gif = Image.open(BytesIO(render_distribution(scores)))
        self.assertEqual(gif.n_frames, 43)
        self.assertEqual(gif.info['loop'], 0)
        self.assertEqual(gif.size, (800, 480))
        for index in range(43):
            gif.seek(index)
            self.assertEqual(gif.info['duration'], 5000 if index == 42 else 2000)
            self.assertEqual(gif.disposal_method, 2)

    def test_fixed_axes_bar_positions_and_embedded_labels(self):
        # Cumulative bars grow while both axes stay fixed through the final frame.
        scores = {number: 0 if number % 2 else 10 for number in range(1, 1001)}
        labels = []
        font_sizes = {}
        original = ImageDraw.ImageDraw.text
        def record(draw, xy, text, *args, **kwargs):
            labels.append(text)
            font_sizes[text] = kwargs['font'].size
            return original(draw, xy, text, *args, **kwargs)
        with patch.object(ImageDraw.ImageDraw, 'text', record):
            data = render_distribution(scores)
        self.assertIn('Simulations #1–1000', labels)
        self.assertIn('1,000 submitted · 1,000 scored', labels)
        self.assertIn('Number of runs', labels)
        self.assertIn('Run high score', labels)
        self.assertEqual(font_sizes['Number of runs'], 15)
        self.assertEqual(font_sizes['Score Distribution'], 17)
        self.assertEqual(font_sizes['Simulations #1–1000'], 14)
        self.assertEqual(font_sizes['Run high score'], 14)
        self.assertEqual(font_sizes['1,000 submitted · 1,000 scored'], 12)
        self.assertEqual(font_sizes['200'], 11)
        self.assertIn('500', labels)
        gif = Image.open(BytesIO(data))
        images = []
        for index in range(gif.n_frames):
            gif.seek(index)
            images.append(gif.convert('RGB'))
        for image in images[1:]:
            self.assertEqual(image.crop((90, 351, 775, 430)).tobytes(),
                             images[0].crop((90, 351, 775, 430)).tobytes())
        for image in images[1:]:
            self.assertEqual(image.crop((0, 110, 90, 351)).tobytes(),
                             images[0].crop((0, 110, 90, 351)).tobytes())
        x = int(PLOT[0] + .5 * (PLOT[2] - PLOT[0]) / 11)
        blue = (76, 155, 232)
        self.assertNotEqual(images[0].getpixel((x, 300)), blue)
        self.assertEqual(images[1].getpixel((x, 345)), blue)
        self.assertNotEqual(images[1].getpixel((x, 150)), blue)
        self.assertEqual(images[-1].getpixel((x, 150)), blue)
        self.assertEqual(data, render_distribution(scores))

    def test_null_zero_and_missing_ids_preserve_reached_checkpoints(self):
        scores = {1: 9, 2: 0}
        self.assertEqual(distribution_frames(scores)[-1][1], [9, 0])
        missing = {number: None for number in range(1, 1001) if number != 50}
        frames = distribution_frames(missing)
        self.assertEqual(len(frames), 22)
        self.assertEqual(frames[1][0], 'Simulations #1–50')
        self.assertEqual(len(frames[1][1]), 49)
        self.assertEqual(frames[2][0], 'Simulations #1–100')
        self.assertEqual(len(frames[2][1]), 99)
        self.assertEqual(len(frames[-2][1]), 999)
        for scores in ({}, {1: None}, {1: 0}, missing):
            gif = Image.open(BytesIO(render_distribution(scores)))
            self.assertEqual(gif.n_frames, len(distribution_frames(scores)))
            gif.seek(gif.n_frames - 1)
            self.assertEqual(gif.info['duration'], 5000)

    def test_second_encoded_frame_shows_first_50_range_despite_missing_id(self):
        scores = {number: 0 for number in range(2, 1055)}
        gif = Image.open(BytesIO(render_distribution(scores)))
        self.assertEqual(gif.n_frames, 23)
        palette = gif.copy()
        gif.seek(1)
        self.assertEqual(gif.info['duration'], 2000)
        # Compare the decoded frame's range label to independently drawn text.
        expected = Image.new('RGB', gif.size, '#101720')
        from PIL import ImageFont
        from ax3l.activity.ScoreDistribution import FONT
        ImageDraw.Draw(expected).text((24, 56), 'Simulations #1–50',
                                      font=ImageFont.truetype(str(FONT), 14), fill='#d5dfeb')
        expected = expected.quantize(palette=palette, dither=Image.Dither.NONE).convert('RGB')
        self.assertEqual(gif.convert('RGB').crop((24, 56, 250, 80)).tobytes(),
                         expected.crop((24, 56, 250, 80)).tobytes())
        self.assertEqual(distribution_frames({1001: 0})[1:3],
                         [('Simulations #1–50', []), ('Simulations #1–100', [])])

    def test_final_y_scale_includes_partial_block_and_is_used_throughout(self):
        scores = {number: number % 50 for number in range(1, 501)}
        scores.update({number: number % 25 for number in range(501, 1001)})
        scores.update({number: 0 for number in range(1001, 1100)})
        ticks = []
        original = ImageDraw.ImageDraw.text
        def record(draw, xy, text, *args, **kwargs):
            if text == 'Score Distribution':
                ticks.append([])
            if xy[0] == PLOT[0] - 10:
                ticks[-1].append(text)
            return original(draw, xy, text, *args, **kwargs)
        with patch.object(ImageDraw.ImageDraw, 'text', record):
            render_distribution(scores)
        self.assertEqual(ticks, [['0', '30', '60', '90', '120', '150']] * 23)

    def test_y_axis_rounds_tallest_bar_count_up_to_a_tick(self):
        original = ImageDraw.ImageDraw.text
        for count, expected in ((0, ['0', '5']), (2, ['0', '5']), (5, ['0', '5']),
                                (6, ['0', '5', '10']), (26, ['0', '10', '20', '30'])):
            with self.subTest(count=count):
                scores = {number: 35 for number in range(1, count + 1)}
                ticks = []
                def record(draw, xy, text, *args, **kwargs):
                    if text == 'Score Distribution':
                        ticks.append([])
                    if xy[0] == PLOT[0] - 10:
                        ticks[-1].append(text)
                    return original(draw, xy, text, *args, **kwargs)
                with patch.object(ImageDraw.ImageDraw, 'text', record):
                    data = render_distribution(scores)
                self.assertEqual(ticks, [expected] * 2)
                if count:
                    gif = Image.open(BytesIO(data))
                    gif.seek(gif.n_frames - 1)
                    image = gif.convert('RGB')
                    x = int(PLOT[0] + (PLOT[2] - PLOT[0]) / 2)
                    y = PLOT[3] - (PLOT[3] - PLOT[1]) // 4
                    self.assertEqual(image.getpixel((x, y)), (76, 155, 232))

    def test_rare_scores_remain_visible_with_large_all_run_counts(self):
        scores = {number: 0 for number in range(1, 1001)}
        scores[1001] = 100
        gif = Image.open(BytesIO(render_distribution(scores)))
        gif.seek(gif.n_frames - 1)
        image = gif.convert('RGB')
        x = int(PLOT[0] + 100.5 * (PLOT[2] - PLOT[0]) / 101)
        self.assertEqual(image.getpixel((x, PLOT[3] - 1)), (76, 155, 232))

    def test_interface_orders_ids_and_closes_connection(self):
        from ax3l.interface.SnakeLab import SnakeLab
        with patch('ax3l.interface.SnakeLab.DbMgr') as db_class:
            db = db_class.return_value
            db.query.return_value = [dict(id=1, high_score=None), dict(id=3, high_score=0),
                                     dict(id=4, high_score=20)]
            self.assertEqual(SnakeLab().get_run_scores(), {1: None, 3: 0, 4: 20})
            db.query.assert_called_once_with('SELECT id, high_score FROM simulation_runs ORDER BY id')
            self.assertFalse(db_class.call_args.kwargs['initialize_event_tables'])
            db.close.assert_called_once()
            db.close.reset_mock()
            db.query.side_effect = RuntimeError('offline')
            with self.assertRaises(RuntimeError):
                SnakeLab().get_run_scores()
            db.close.assert_called_once()

    def test_http_page_snapshot_empty_and_failure(self):
        from base64 import b64decode
        import re
        from threading import Thread
        from urllib.error import HTTPError
        from urllib.request import urlopen
        from ax3l.server.ReportingServer import make_server
        snake = self.enterContext(patch('ax3l.server.ReportingServer.SnakeLab')).return_value
        server = make_server('127.0.0.1', 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f'http://127.0.0.1:{server.server_port}/score-distribution'
            snake.get_run_scores.return_value = {1: 0, 2: 4, 3: 9, 4: None}
            with urlopen(url) as response:
                page = response.read().decode()
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertIn('All simulations: 4 (3 scored).', page)
            self.assertIn('every 50 simulations (#1–50, #1–100, …)', page)
            self.assertIn('every 50 simulation IDs', page)
            self.assertNotIn('Plotly', page)
            self.assertIn('Scores refresh automatically', page)
            self.assertIn('data-refresh-seconds="60"', page)
            self.assertIn('href="/">Back to reports</a>', page)
            encoded = re.search(r'data:image/gif;base64,([^" ]+)', page)[1]
            gif = Image.open(BytesIO(b64decode(encoded)))
            self.assertEqual(gif.n_frames, 2)
            snake.get_run_scores.assert_called_once()
            # Refreshes must include both new submissions and newly recorded scores.
            snake.get_run_scores.return_value = {1: 0, 2: 4, 3: 9, 4: 15, 5: None}
            with urlopen(url) as response:
                updated = response.read().decode()
            self.assertIn('All simulations: 5 (4 scored).', updated)
            updated_gif = re.search(r'data:image/gif;base64,([^" ]+)', updated)[1]
            self.assertNotEqual(updated_gif, encoded)
            self.assertEqual(b64decode(updated_gif), render_distribution(snake.get_run_scores.return_value))
            snake.get_run_scores.return_value = {}
            with urlopen(url) as response:
                self.assertIn('No scores recorded yet.', response.read().decode())
            snake.get_run_scores.side_effect = RuntimeError('offline')
            with patch('ax3l.interface.ReportHandler.logging.exception'):
                with self.assertRaises(HTTPError) as error:
                    urlopen(url)
            self.assertEqual(error.exception.code, 500)
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
