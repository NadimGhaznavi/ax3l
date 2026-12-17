"""Render the latest cumulative score checkpoints on fixed axes."""

from base64 import b64encode
from collections import Counter, deque
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ax3l.activity.PlotTicks import tick_step
from ax3l.constants.DScoreDistribution import DScoreDistribution


FONT = Path(__file__).parent / 'fonts' / 'DejaVuSansMono.ttf'
SIZE = (800, 480)
PLOT = (90, 110, 775, 350)


def _checkpoint_ids(maximum_id: int) -> deque[int]:
    """Double the step every ten checkpoints, reserving one frame for all runs."""
    checkpoints = deque(maxlen=DScoreDistribution.MAX_FRAMES - 1)
    interval = DScoreDistribution.INITIAL_INTERVAL
    last = interval
    count = 0
    while last < maximum_id:
        checkpoints.append(last)
        count += 1
        if count % DScoreDistribution.MAX_FRAMES == 0:
            interval *= 2
        last += interval
    return checkpoints


def distribution_frames(scores: dict[int, int | None]) -> list[tuple[str, list[int | None]]]:
    """Keep earlier scores in every retained frame, even across gaps in IDs."""
    rows = sorted(scores.items())
    checkpoints = _checkpoint_ids(rows[-1][0] if rows else 0)
    frames = []
    if len(checkpoints) + 1 < DScoreDistribution.MAX_FRAMES:
        frames.append(('Before simulation #1', []))
    cumulative = []
    position = 0
    for last in checkpoints:
        while position < len(rows) and rows[position][0] <= last:
            cumulative.append(rows[position][1])
            position += 1
        frames.append((f'Simulations #1–{last}', cumulative.copy()))
    label = f'All simulations #{rows[0][0]}–{rows[-1][0]}' if rows else 'All simulations'
    frames.append((label, [score for _, score in rows]))
    return frames


def render_distribution(scores: dict[int, int | None]) -> bytes:
    """Use the final all-run distribution's X and Y scales in every frame."""
    frames = distribution_frames(scores)
    all_counts = Counter(score for score in scores.values() if score is not None)
    low = min(all_counts, default=0) // 5 * 5
    high = (max(all_counts, default=0) + 4) // 5 * 5
    maximum_count = max(all_counts.values(), default=0)
    y_step = tick_step(maximum_count, intervals=5)
    ceiling = max(y_step, (maximum_count + y_step - 1) // y_step * y_step)
    x_step = tick_step(high - low)
    fonts = {size: ImageFont.truetype(str(FONT), size) for size in (11, 12, 14, 15, 17)}
    left, top, right, bottom = PLOT
    bin_width = (right - left) / (high - low + 1)

    def x_position(score):
        return left + (score - low + .5) * bin_width

    images = []
    for label, values in frames:
        image = Image.new('RGB', SIZE, '#101720')
        draw = ImageDraw.Draw(image)
        draw.text((24, 16), 'Score Distribution', font=fonts[17], fill='#d5dfeb')
        draw.text((24, 56), label, font=fonts[14], fill='#d5dfeb')
        draw.rectangle(PLOT, fill='#151f2b')
        for value in range(0, ceiling + 1, y_step):
            y = bottom - (bottom - top) * value / ceiling
            draw.line((left, y, right, y), fill='#40566e')
            draw.text((left - 10, y), f'{value:,}', anchor='rm', font=fonts[11], fill='#a7b8cb')
        first_tick = (low + x_step - 1) // x_step * x_step
        ticks = range(first_tick, high + 1, x_step)
        for value in ticks:
            x = x_position(value)
            draw.line((x, top, x, bottom), fill='#40566e')
            draw.text((x, bottom + 20), str(value), anchor='mm', font=fonts[11], fill='#a7b8cb')
        counts = Counter(score for score in values if score is not None)
        for score, count in sorted(counts.items()):
            x = x_position(score)
            y = min(bottom - 1, bottom - (bottom - top) * count / ceiling)
            half_width = bin_width * .92 / 2
            border = min(4, int(half_width / 2), int((bottom - y) / 3))
            draw.rectangle((x - half_width, y, x + half_width, bottom - 1),
                           fill='#4c9be8', outline='#101923', width=border)
        draw.line((left, top, left, bottom), fill='#a7b8cb')
        draw.line((left, bottom, right, bottom), fill='#a7b8cb')
        draw.text(((left + right) / 2, 410), 'Run high score', anchor='mm',
                  font=fonts[14], fill='#d5dfeb')
        # Rotate a transparent label to keep the histogram's vertical Y title.
        axis = Image.new('RGBA', (220, 28))
        ImageDraw.Draw(axis).text((110, 14), 'Number of runs', anchor='mm',
                                 font=fonts[15], fill='#d5dfeb')
        axis = axis.rotate(90, expand=True)
        image.paste(axis, (8, 120), axis)
        draw.text((24, 450), f'{len(values):,} submitted · {sum(counts.values()):,} scored',
                  font=fonts[12], fill='#a7b8cb')
        images.append(image)
    # Share one palette so fixed axes and text retain identical colours in every frame.
    palette = images[-1].quantize(colors=256)
    images = [image.quantize(palette=palette, dither=Image.Dither.NONE) for image in images]
    output = BytesIO()
    images[0].save(output, format='GIF', save_all=True, append_images=images[1:],
                   duration=[DScoreDistribution.FRAME_SECONDS * 1000] * (len(images) - 1)
                   + [DScoreDistribution.FINAL_FRAME_SECONDS * 1000], loop=0, disposal=2)
    return output.getvalue()


def distribution(scores: dict[int, int | None]) -> dict:
    """Keep the animation and page counts in the same database snapshot."""
    longest_playback = ((DScoreDistribution.MAX_FRAMES - 1) * DScoreDistribution.FRAME_SECONDS
                        + DScoreDistribution.FINAL_FRAME_SECONDS)
    return dict(total=len(scores), scored=sum(score is not None for score in scores.values()),
                initial_interval=DScoreDistribution.INITIAL_INTERVAL,
                max_frames=DScoreDistribution.MAX_FRAMES,
                refresh_seconds=max(DScoreDistribution.REFRESH_SECONDS, longest_playback),
                animation=b64encode(render_distribution(scores)).decode('ascii'))
