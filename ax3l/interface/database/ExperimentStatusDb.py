"""Read current or historical single-view experiments and their conversations."""

from ax3l.constants.DEventCategory import DEventCategory as Events
from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.ExperimentDb import ExperimentDb


class ExperimentStatusDb:
    def __init__(self, db: DbMgr):
        self._db = db

    def read(self, experiment_id: str | None = None) -> dict | None:
        experiments = ExperimentDb(self._db)
        state = experiments.load(experiment_id)
        if state is None and experiment_id is not None:
            return None
        navigation = self._navigation(state.experiment_id) if state else dict(previous_id=None, next_id=None)
        navigation["is_live"] = experiment_id is None
        if state is None or state.baseline or state.seed_baseline:
            return dict(state=state, events=[], selection_config=None, navigation=navigation)
        events = self._db.query("""
            SELECT e.event_id, e.occurred_at, CURRENT_TIMESTAMP(6) AS observed_at,
                   e.name, e.category, e.log_level, e.source_name,
                   e.process_id, e.parent_event_id, e.parameter,
                   CASE WHEN e.category = %s AND e.name = %s THEN NULL ELSE m.content END AS content
            FROM events e JOIN event_messages m USING (event_id)
            WHERE e.process_id = %s AND e.parameter = %s
            ORDER BY e.event_id
        """, (Events.Conversation.CATEGORY, Events.Conversation.PROMPT, state.experiment_id, state.view_name))
        return dict(state=state, events=events, navigation=navigation,
                    selection_config=experiments.initial_config(state.experiment_id))

    def _navigation(self, experiment_id: str) -> dict:
        """Step between experiments, skipping repeated checkpoints of the same view."""
        rows = self._db.query("""
            SELECT
                (SELECT process_id FROM events
                 WHERE category = %s AND name = %s AND event_id < first.event_id
                 ORDER BY event_id DESC LIMIT 1) AS previous_id,
                (SELECT process_id FROM events
                 WHERE category = %s AND name = %s AND event_id > first.event_id
                   AND process_id <> first.process_id
                 ORDER BY event_id LIMIT 1) AS next_id
            FROM events first
            WHERE first.category = %s AND first.name = %s AND first.process_id = %s
            ORDER BY first.event_id LIMIT 1
        """, (Events.Configuration.CATEGORY, Events.Configuration.STATE_SAVED,
              Events.Configuration.CATEGORY, Events.Configuration.STATE_SAVED,
              Events.Configuration.CATEGORY, Events.Configuration.STATE_SAVED, experiment_id))
        return rows[0]
