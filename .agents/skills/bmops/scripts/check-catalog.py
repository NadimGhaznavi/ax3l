"""Check a saved BMOps catalog without contacting the service."""
import argparse
import json
import re
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("application")
    parser.add_argument("environment")
    parser.add_argument("service")
    parser.add_argument("--operation")
    parser.add_argument("--job")
    args = parser.parse_args()
    if args.job and args.service != "scheduling":
        parser.error("--job requires scheduling")
    try:
        data = json.load(sys.stdin)
    except (ValueError, RecursionError):
        sys.exit("Invalid catalog JSON. Stop and check the discovery result.")
    if not isinstance(data, dict) or type(data.get("protocol")) is not int or data["protocol"] != 1:
        sys.exit("Unsupported catalog protocol. This skill requires protocol 1.")
    if (data.get("application"), data.get("environment")) != (args.application, args.environment):
        sys.exit("Unexpected application or environment. Stop and check the scope.")
    services = data.get("services")
    if not isinstance(services, dict):
        sys.exit("Invalid catalog services. Stop and check the discovery result.")
    for name, offer in services.items():
        if not isinstance(offer, dict):
            sys.exit("Invalid catalog services. Stop and check the discovery result.")
        if name == "attempt" and ((args.application, args.environment) != ("snakelab4", "dev")
                or offer.get("history") not in ("primary", "control")
                or not isinstance(offer.get("approval_revision"), str)
                or not re.fullmatch("[a-f0-9]{32}", offer["approval_revision"])):
            sys.exit("Invalid attempt binding. Stop and reconcile the original approval.")
        if name == "dynamic_dns":
            label = "[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
            hostname, revision = offer.get("hostname"), offer.get("approval_revision")
            if (not isinstance(hostname, str) or len(hostname) > 253
                    or not re.fullmatch(rf"{label}(?:[.]{label})+", hostname)
                    or not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{32}", revision)):
                sys.exit("Invalid dynamic DNS grant. Check the approved hostname and revision.")
        operations = offer.get("operations")
        if not isinstance(operations, list) or not all(isinstance(op, str) for op in operations):
            sys.exit("Invalid service operations. Stop and check the client and server versions.")
        if name == "inference" and (
                args.environment != "dev" or offer.keys() != {"operations", "approval_revision"}
                or operations != ["request-inference", "inference-access"]
                or not isinstance(offer["approval_revision"], str)
                or not re.fullmatch("[0-9a-f]{32}", offer["approval_revision"])):
            sys.exit("Invalid inference grant. Check the development scope and approval.")
        if name == "scheduling":
            jobs = offer.get("jobs")
            if (offer.get("provider") != "bmcal" or not isinstance(jobs, list) or not jobs
                    or operations not in (["request-schedule"], ["record-schedule"],
                                          ["request-schedule", "record-schedule"])
                    or not all(isinstance(j, dict) and j.keys() == {"job", "approval_revision"}
                               and isinstance(j["job"], str) and re.fullmatch("[a-z][a-z0-9-]{0,39}", j["job"])
                               and isinstance(j["approval_revision"], str)
                               and re.fullmatch("[0-9a-f]{32}", j["approval_revision"]) for j in jobs)
                    or len({j["job"] for j in jobs}) != len(jobs)
                    or len({j["approval_revision"] for j in jobs}) != len(jobs)):
                sys.exit("Invalid BMCal schedule offer. Check the job and approval revision.")
        if name == "iam":
            roles = offer.get("roles")
            if (not isinstance(roles, list) or not roles
                    or not all(isinstance(role, str) and re.fullmatch("[a-z][a-z0-9-]{0,31}", role) for role in roles)
                    or "appadmin" in roles or len(set(roles)) != len(roles)
                    or not isinstance(offer.get("origin"), str)
                    or not re.fullmatch(r"https://[a-z0-9.-]+(:[0-9]{1,5})?", offer["origin"])
                    or not isinstance(offer.get("approval_revision"), str)
                    or not re.fullmatch("[0-9a-f]{32}", offer["approval_revision"])
                    or len(set(operations)) != len(operations)
                    or set(operations) - {"request", "status", "history", "provision", "inspect", "delegate",
                                          "withdraw", "review", "bind", "sessions", "revoke", "hold", "finish"}):
                sys.exit("Invalid IAM offer. Check the approved origin, roles and revision.")
        if name == "dynamic_dns" and ("observe-dns" not in operations
                or len(set(operations)) != len(operations)
                or set(operations) - {"start-dns", "observe-dns", "retire-dns"}):
            sys.exit("Invalid dynamic DNS operations.")
    if args.service not in services:
        sys.exit(f"{args.service} unavailable in this scope. Report the gap to the owner "
                 "and preserve existing services.")
    operations = services[args.service]["operations"]
    if args.operation and args.operation not in operations:
        sys.exit("Operation unavailable to this caller. Check the role and enrollment state.")
    result = {"service": args.service, "operations": operations}
    if args.service == "inference":
        result["approval_revision"] = services["inference"]["approval_revision"]
    if args.job:
        job = next((j for j in services[args.service]["jobs"] if j["job"] == args.job), None)
        if not job:
            sys.exit("Job unavailable in this scope. Check the approved schedule.")
        result.update(job)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
