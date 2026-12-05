"""Request a standalone publication without waiting for rendering or data access."""

import subprocess
import sys


class LivePublication:
    def __init__(self):
        self._process: subprocess.Popen | None = None

    def request(self) -> None:
        if self._process is not None and self._process.poll() is None:
            return
        try:
            self._process = subprocess.Popen(
                [sys.executable, "-B", "-m", "ax3l.server.PublishLive"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except OSError:
            # Live publication is optional; failure must not interrupt experiments.
            pass
