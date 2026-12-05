"""Run one manual publication of the current golden high-score game."""

import argparse
import json
from pathlib import Path

from ax3l.app.reporting.GoldenGameExport import GoldenGameExport, GoldenGameUnavailable
from ax3l.constants.DReportMgr import DReportMgr
from ax3l.interface.LiveExportStore import LiveExportStore
from ax3l.interface.SimulationGifStore import SimulationGifStore
from ax3l.interface.SnakeLab import SnakeLab
from ax3l.presentation.reporting.SimulationAnimation import SimulationAnimation


def _duration(value: str) -> int:
    duration = int(value)
    if duration < 10:
        raise argparse.ArgumentTypeError("GIF frame duration must be at least 10 ms")
    return duration


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("/srv/ax3llive"))
    parser.add_argument("--gif-dir", type=Path, default=DReportMgr.GIF_DIRECTORY)
    parser.add_argument("--gif-duration-ms", type=_duration, default=DReportMgr.GIF_DURATION_MS)
    args = parser.parse_args(argv)
    exporter = GoldenGameExport(
        SnakeLab(), SimulationGifStore(args.gif_dir, SimulationAnimation.VERSION, args.gif_duration_ms),
        LiveExportStore(args.output_dir), args.gif_duration_ms,
    )
    try:
        snapshot = exporter.publish()
    except GoldenGameUnavailable as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
