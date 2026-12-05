"""Publish immutable game images before atomically replacing their JSON pointer."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


class LiveExportStore:
    def __init__(self, directory: Path):
        self.directory = directory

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
