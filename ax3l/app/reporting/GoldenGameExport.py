"""Export one completed golden run without changing experimental state."""

from datetime import datetime, timezone

from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.EventLogDb import EventLogDb
from ax3l.interface.LiveExportStore import LiveExportStore
from ax3l.interface.SimulationGifStore import SimulationGifStore
from ax3l.interface.SnakeLab import SnakeLab
from ax3l.presentation.reporting.SimulationAnimation import SimulationAnimation


class GoldenGameUnavailable(RuntimeError):
    """The current golden run has no completed result or captured game yet."""


class GoldenGameExport:
    def __init__(self, snake: SnakeLab, gifs: SimulationGifStore,
                 destination: LiveExportStore, duration_ms: int):
        self._snake = snake
        self._gifs = gifs
        self._destination = destination
        self._duration_ms = duration_ms

    def publish(self) -> dict:
        db = DbMgr(initialize_event_tables=False)
        try:
            golden = EventLogDb(db).current_golden_config()
        finally:
            db.close()
        if golden is None:
            raise GoldenGameUnavailable("No golden configuration has been recorded yet.")
        run_id = golden["process_id"]
        run = self._snake.get_run_summary(run_id)
        if run is None or run["completed_at"] is None or run["high_score"] is None:
            raise GoldenGameUnavailable("The current golden simulation has no completed result yet.")
        try:
            animation = self._gifs.path(run_id).read_bytes()
        except FileNotFoundError:
            frames = self._snake.get_highscore_frames(run_id)
            if frames is None:
                raise GoldenGameUnavailable("The current golden simulation has no captured game.") from None
            animation = SimulationAnimation.render(frames, self._duration_ms, simulation_id=run["id"])
        metadata = dict(
            schema_version=1, run_id=run_id, simulation_number=run["id"],
            high_score=run["high_score"], exported_at=datetime.now(timezone.utc).isoformat(),
        )
        return self._destination.publish(metadata, animation)
