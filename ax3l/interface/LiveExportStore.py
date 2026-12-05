"""Publish immutable game images before atomically replacing their JSON pointer."""

from collections.abc import Iterator
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


class LiveExportStore:
    def __init__(self, directory: Path):
        self.directory = directory

    @contextmanager
    def publication(self) -> Iterator[bool]:
        """Reject simultaneous automatic or manual publishers without waiting."""
        self.directory.mkdir(parents=True, exist_ok=True)
        with (self.directory / ".publication.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
            try:
                yield True
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def asset(self, body: bytes, suffix: str, folder: str = "assets") -> str:
        """Reuse immutable assets and return a URL relative to the snapshot."""
        relative = Path(folder) / f"{sha256(body).hexdigest()}{suffix}"
        destination = self.directory / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.parent.chmod(0o755)
        if not destination.is_file():
            self._write(destination, body)
        return relative.as_posix()

    def previous_dashboard(self) -> dict | None:
        try:
            return json.loads((self.directory / "dashboard.json").read_text())
        except FileNotFoundError:
            return None

    def publish_dashboard(self, snapshot: dict) -> None:
        """Replace the pointer only after every referenced asset is available."""
        body = (json.dumps(snapshot, indent=2, allow_nan=False) + "\n").encode("utf-8")
        self._write(self.directory / "dashboard.json", body)

    def publish(self, metadata: dict, animation: bytes) -> dict:
        game = Path("games") / f"{sha256(animation).hexdigest()}.gif"
        snapshot = {**metadata, "gif_url": game.as_posix()}
        body = (json.dumps(snapshot, indent=2, allow_nan=False) + "\n").encode("utf-8")
        self.directory.mkdir(parents=True, exist_ok=True)
        games = self.directory / game.parent
        games.mkdir(exist_ok=True)
        games.chmod(0o755)
        destination = self.directory / game
        if not destination.is_file():
            self._write(destination, animation)
        self._write(self.directory / "golden.json", body)
        return snapshot

    @staticmethod
    def _write(destination: Path, body: bytes) -> None:
        with NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            try:
                file.write(body)
                file.close()
                temporary.chmod(0o644)
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
