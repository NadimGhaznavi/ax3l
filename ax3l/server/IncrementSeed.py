"""Queue a seed increment at the next completed view boundary."""

import argparse

from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.ExperimentDb import ExperimentDb


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    db = DbMgr()
    try:
        ExperimentDb(db).request_seed_rotation()
    finally:
        db.close()
    print("Seed increment queued. After the current view finishes, Ax3l will run golden "
          "on the next seed and adopt its score as the new golden baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
