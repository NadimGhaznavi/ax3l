"""Reserve one MariaDB catalog using the owner-only enrollment procedure."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


PROCEDURE = "database.enroll/1"
MAX_MANIFEST = 16384


def require(ok, message):
    if not ok:
        raise ValueError(message)


def call(path, action, *options):
    command = ["bmops", action, str(path), "--json", *options]
    if action != "validate":
        command.extend(["--lab", "--details"])
    result = subprocess.run(command, capture_output=True, timeout=90)
    require(result.returncode == 0, f"{action} failed. Check the scoped service before retrying.")
    reply = json.loads(result.stdout)
    require(isinstance(reply, dict) and "error" not in reply, f"Invalid {action} reply.")
    return reply


def reserve(run, app, env, name, owner, *, apply):
    scope = {"application": app, "environment": env}
    catalog = f"bm{env}{name}"
    require(run("validate") == dict(scope, valid=True, catalog=catalog),
            "Expected the approved database-only manifest.")

    def scoped(action, *options):
        reply = run(action, *options)
        require(all(reply.get(k) == v for k, v in scope.items()), "Unexpected scope.")
        if action in ("catalog", "inventory", "history"):
            require(type(reply.get("protocol")) is int and reply["protocol"] == 1,
                    "Unsupported protocol.")
        if action in ("inventory", "history"):
            view = "inventory" if action == "inventory" else "provisioning"
            require(reply.get("view") == view and reply.get("owner") == owner,
                    "Unexpected view or owner.")
        return reply

    offer = scoped("catalog")
    db = offer["services"]["database"]
    require(db["engine"] == "mariadb" and db["name_pattern"] == "[a-z][a-z0-9]{0,39}",
            "Unexpected database contract.")
    existing = scoped("inventory")["enrollment"]
    if existing is None:
        require(offer["revision"] is None and db["operations"] == ["enroll"],
                "No initial owner-only enrollment offer.")
        require(apply, "No reservation. Use --apply only for an approved new enrollment.")
        # At most one write. After a lost response the same command without
        # --apply reconciles the reservation from the authenticated journal.
        initial = scoped("enroll")
        existing = scoped("inventory")["enrollment"]
    else:
        require(offer["revision"] == existing["revision"] and db["operations"] == [],
                "Reconcile the existing enrollment or role before continuing.")
        initial = None

    status = scoped("status")
    resource = status["resource_id"]
    require(isinstance(resource, str) and re.fullmatch("[0-9a-f]{32}", resource),
            "Invalid resource identifier.")
    expected = dict(scope, state="enrolled", reason=None, catalog=catalog,
                    resource_id=resource, revision=resource + ".1")
    database = dict(state="enrolled", previously_verified=False, reason=None)
    require(status == dict(expected, services={"database": database})
            and (initial is None or initial == status), "Enrollment did not match the request.")
    event = existing["event_id"]
    require(type(event) is int and event > 0 and existing == dict(
        expected, event_id=event, next_role="operator",
        services={"database": database, "credential": dict(database, for_service="database")}),
        "Inventory does not match status.")
    history = scoped("history", "--provisioning")
    records = history["records"]
    require(history["before"] is None and isinstance(records, list) and len(records) == 1
            and type(records[0]["event_id"]) is int and records[0]["event_id"] == event
            and records[0]["actor"] == owner and records[0]["state"] == "enrolled",
            "Enrollment event or owner mismatch.")
    return dict(expected, procedure=PROCEDURE, event_id=event, owner=owner,
                occurred_at=records[0]["occurred_at"], database_ready=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--application", required=True)
    parser.add_argument("--environment", required=True, choices=("dev", "qa", "prod"))
    parser.add_argument("--database", required=True)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--apply", action="store_true", help="Allow one initial enrollment.")
    args = parser.parse_args()
    try:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "bmops.json"
            with args.manifest.open("rb") as stream:
                document = stream.read(MAX_MANIFEST + 1)
            require(len(document) <= MAX_MANIFEST, "Manifest too large.")
            path.write_bytes(document)
            result = reserve(lambda *a: call(path, *a), args.application, args.environment,
                             args.database, args.owner, apply=args.apply)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.TimeoutExpired) as exc:
        message = str(exc) if type(exc) is ValueError else "Could not confirm the reservation."
        print(message, "Check status and rerun without --apply before any retry.", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
