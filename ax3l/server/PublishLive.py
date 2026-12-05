"""Publish one live dashboard snapshot, silently rejecting failures and overlap."""

import argparse
from pathlib import Path

from ax3l.app.reporting.LiveDashboardExport import LiveDashboardExport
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DReportMgr.LIVE_DIRECTORY)
    parser.add_argument("--gif-dir", type=Path, default=DReportMgr.GIF_DIRECTORY)
    parser.add_argument("--gif-duration-ms", type=_duration, default=DReportMgr.GIF_DURATION_MS)
    args = parser.parse_args(argv)
    try:
        destination = LiveExportStore(args.output_dir)
        with destination.publication() as acquired:
            if not acquired:
                return 1
            LiveDashboardExport(
                SnakeLab(), SimulationGifStore(args.gif_dir, SimulationAnimation.VERSION, args.gif_duration_ms),
                destination, args.gif_duration_ms,
            ).publish()
    except Exception:
        # Deliberate publication boundary: the experiment and manual command stay
        # silent on failure. Export components still raise normally for testing.
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
