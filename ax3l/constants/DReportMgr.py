from typing import Final
from pathlib import Path


class DReportMgr:
    LIVE_DIRECTORY: Final[Path] = Path("/srv/ax3llive")
    GIF_DIRECTORY: Final[Path] = Path("/opt/prod/ax3l/games")
    GIF_DURATION_MS: Final[int] = 75
    BACKGROUND_REFRESH_SECONDS: Final[int] = 60
    SIMULATION_BUCKET_SIZE: Final[int] = 20
    REQUEST_TIMEOUT_SECONDS: Final[int] = 30
