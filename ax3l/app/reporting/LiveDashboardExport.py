"""Publish dashboard data and immutable record assets independently of experiments."""

from datetime import datetime, timezone
import json

from plotly.offline import get_plotlyjs

from ax3l.activity.ExperimentHighscores import highscore_figure
from ax3l.activity.LiveCharts import histogram
from ax3l.app.reporting.ReportingRefresh import ReportingRefresh
from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.EventLogDb import EventLogDb
from ax3l.interface.database.LiveDashboardDb import LiveDashboardDb
from ax3l.interface.LiveExportStore import LiveExportStore
from ax3l.interface.SimulationGifStore import SimulationGifStore
from ax3l.interface.SnakeLab import SnakeLab
from ax3l.presentation.reporting.LiveRenderer import LiveRenderer
from ax3l.presentation.reporting.SimulationAnimation import SimulationAnimation


class LiveDashboardExport:
    def __init__(self, snake: SnakeLab, gifs: SimulationGifStore,
                 destination: LiveExportStore, duration_ms: int):
        self._snake = snake
        self._gifs = gifs
        self._destination = destination
        self._duration_ms = duration_ms
        self._renderer = LiveRenderer()

    def publish(self) -> dict:
        db = DbMgr(initialize_event_tables=False)
        try:
            totals = ReportingRefresh(db).refresh(initialize=True)
            with db.transaction():
                events = EventLogDb(db)
                data = LiveDashboardDb(db)
                records = data.record_runs()
                golden = events.current_golden_config()
                current = data.current_high_score(golden["process_id"]) if golden else None
                history = events.experiment_highscores()
                scores = data.scores()
        finally:
            db.close()

        # Stored record assets are immutable. Reuse them across publications,
        # invalidating only when the animation format or frame duration changes.
        rendering = f"v{SimulationAnimation.VERSION}-{self._duration_ms}ms"
        previous = self._destination.previous_dashboard()
        cached = ({record["run_id"]: record for record in previous["records"]}
                  if previous is not None and previous["rendering"] == rendering else {})
        published = [self._record(record, cached.get(record["run_id"])) for record in records]
        figure = highscore_figure(history, totals["simulations_submitted"])
        plots = dict(highscores=json.loads(figure.to_json()) if figure is not None else None,
                     distribution=histogram(scores))
        snapshot = dict(
            schema_version=1, rendering=rendering,
            exported_at=datetime.now(timezone.utc).isoformat(),
            stats={**totals, "high_score": current,
                   "all_time_high_score": records[-1]["high_score"] if records else None},
            best_game=published[-1] if published else None,
            records=list(reversed(published)),
            plots_url=self._destination.asset(json.dumps(plots, allow_nan=False).encode(), ".json"),
            plotly_url=self._destination.asset(get_plotlyjs().encode(), ".js"),
        )
        self._destination.publish_dashboard(snapshot)
        return snapshot

    def _record(self, record: dict, cached: dict | None) -> dict:
        if cached is not None:
            return cached
        run_id = record["run_id"]
        try:
            animation = self._gifs.path(run_id).read_bytes()
        except FileNotFoundError:
            frames = self._snake.get_highscore_frames(run_id)
            if frames is None:
                raise RuntimeError(f"Record simulation {record['id']} has no captured game.")
            animation = SimulationAnimation.render(frames, self._duration_ms,
                                                   simulation_id=record["id"])
        gif_url = self._destination.asset(animation, ".gif", "games")
        config = self._snake.get_config(run_id)
        if config is None:
            raise RuntimeError(f"Record simulation {record['id']} has no saved configuration.")
        config_url = self._destination.asset(
            self._renderer.configuration(record, config), ".html")
        simulation_url = self._destination.asset(
            self._renderer.game(record, gif_url, config_url), ".html", "simulations")
        return dict(run_id=run_id, simulation_number=record["id"], high_score=record["high_score"],
                    completed_at=record["completed_at"].replace(tzinfo=timezone.utc).isoformat(),
                    gif_url=gif_url, config_url=config_url, simulation_url=simulation_url)
