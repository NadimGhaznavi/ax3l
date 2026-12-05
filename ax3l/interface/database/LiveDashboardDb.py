"""Read the public dashboard's source data without changing experiment state."""

from ax3l.constants.DSnakeLab import DSnakeLab
from ax3l.interface.database.DbMgr import DbMgr


class LiveDashboardDb:
    def __init__(self, db: DbMgr):
        self._db = db

    def record_runs(self) -> list[dict]:
        """Keep strict lifetime improvements in completion order, across all seeds."""
        return self._db.query(f"""
            WITH completed AS (
                SELECT id, run_id, high_score, completed_at,
                       MAX(high_score) OVER (
                           ORDER BY completed_at, id
                           ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
                       ) AS previous_record
                FROM `{DSnakeLab.DATABASE}`.simulation_runs
                WHERE status = 'completed' AND high_score IS NOT NULL
                  AND completed_at IS NOT NULL
            )
            SELECT id, run_id, high_score, completed_at FROM completed
            WHERE previous_record IS NULL OR high_score > previous_record
            ORDER BY completed_at, id
        """)

    def current_high_score(self, run_id: str) -> int | None:
        rows = self._db.query(f"""
            SELECT high_score FROM `{DSnakeLab.DATABASE}`.simulation_runs
            WHERE run_id = %s
        """, (run_id,))
        return rows[0]["high_score"] if rows else None

    def scores(self) -> dict[int, int | None]:
        return {row["id"]: row["high_score"] for row in self._db.query(f"""
            SELECT id, high_score FROM `{DSnakeLab.DATABASE}`.simulation_runs ORDER BY id
        """)}
