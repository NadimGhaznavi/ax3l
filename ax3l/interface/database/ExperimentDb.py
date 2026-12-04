"""Read and save four-view checkpoints through the shared event database."""

from dataclasses import asdict
import json

from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.EventLogDb import EventLogDb
from ax3l.constants.DEventCategory import DEventCategory as Events
from ax3l.entities.ExperimentState import ExperimentState
from ax3l.entities.ViewProposal import ViewProposal
from ax3l.entities.ViewHistory import ViewHistory


class ExperimentDb:
    def __init__(self, db: DbMgr):
        self._db = db

    def load(self, experiment_id: str | None = None) -> ExperimentState | None:
        condition = " AND e.process_id = %s" if experiment_id is not None else ""
        params = (Events.Configuration.CATEGORY, Events.Configuration.STATE_SAVED)
        if experiment_id is not None:
            params += (experiment_id,)
        rows = self._db.query("""
            SELECT m.content FROM events e JOIN event_messages m USING (event_id)
            WHERE e.category = %s AND e.name = %s
        """ + condition + " ORDER BY e.event_id DESC LIMIT 1", params)
        if not rows:
            return None
        data = json.loads(rows[0]["content"])
        data["proposals"] = {name: ViewProposal(**proposal) for name, proposal in data["proposals"].items()}
        if data["golden_history"] is not None:
            history = data["golden_history"]
            history["proposal"] = ViewProposal(**history["proposal"])
            data["golden_history"] = ViewHistory(**history)
        return ExperimentState(**data)

    def save(self, state: ExperimentState) -> None:
        EventLogDb(self._db).log(Events.Configuration.STATE_SAVED, Events.Configuration.CATEGORY, "INFO",
                     json.dumps(asdict(state), allow_nan=False), process_id=state.experiment_id)

    def request_seed_rotation(self) -> int:
        """Queue a rotation separately from the running experiment's checkpoints."""
        return EventLogDb(self._db).log(
            Events.Configuration.SEED_ROTATION_REQUESTED, Events.Configuration.CATEGORY, "INFO",
            "Increment the seed after the current view finishes.",
        )

    def seed_rotation_request_id(self) -> int:
        rows = self._db.query("""
            SELECT event_id FROM events WHERE category = %s AND name = %s
            ORDER BY event_id DESC LIMIT 1
        """, (Events.Configuration.CATEGORY, Events.Configuration.SEED_ROTATION_REQUESTED))
        return rows[0]["event_id"] if rows else 0

    def initial_config(self, experiment_id: str) -> dict:
        rows = self._db.query("""
            SELECT JSON_EXTRACT(m.content, '$.config') AS config
            FROM events e JOIN event_messages m USING (event_id)
            WHERE e.category = %s AND e.name = %s AND e.process_id = %s
            ORDER BY e.event_id LIMIT 1
        """, (Events.Configuration.CATEGORY, Events.Configuration.STATE_SAVED, experiment_id))
        return json.loads(rows[0]["config"])

    def comparison(self, run_id: str) -> dict | None:
        rows = self._db.query("""
            SELECT m.content FROM events e JOIN event_messages m USING (event_id)
            WHERE e.category = %s AND e.name = %s AND e.process_id = %s
            ORDER BY e.event_id DESC LIMIT 1
        """, (Events.Configuration.CATEGORY, Events.Configuration.COMPARED, run_id))
        return json.loads(rows[0]["content"]) if rows else None

    def run_events(self, run_id: str) -> dict[str, int]:
        rows = self._db.query("""
            SELECT name, event_id FROM events WHERE process_id = %s AND
                ((category = %s AND name = %s) OR (category = %s AND name IN (%s, %s, %s, %s, %s)))
        """, (run_id, Events.Configuration.CATEGORY, Events.Configuration.PROPOSAL_ACCEPTED,
              Events.SnakeLab.CATEGORY, Events.SnakeLab.SUBMITTED, Events.SnakeLab.STARTED,
              Events.SnakeLab.COMPLETED, Events.SnakeLab.CANCELLED, Events.SnakeLab.FAILED))
        return {row["name"]: row["event_id"] for row in rows}
