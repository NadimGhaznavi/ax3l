"""Operator-only, one-time import of the externally issued Ax3l project key."""

import os
from pathlib import Path
import subprocess
import sys

import credentials

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ax3l.interface.Agents import Agents, KEY, project_key


def provision():
    os.umask(0o077)
    stage = Path.home() / ".config/ax3l6/project-key.staging"
    value = project_key(stage).encode()
    Agents(stage).check("gpt-6.3-astra")
    item = credentials.manifest()["openai"]
    if item != dict(type="external", vault="ax3l6-dev-openai"):
        raise ValueError("Unexpected project credential manifest")
    vault = item["vault"]
    owner = "ax3l6-dev-openai"
    raw = credentials.command(["ipa", "vault-find", "--shared", "--name", vault, "--raw", "--all"], find=True)
    if raw is None:
        credentials.command(["ipa", "vault-add", vault, "--shared", "--type", "standard", "--desc", owner])
        credentials.vault_data(vault, value)
    elif "description: " + owner not in [s.strip() for s in raw.decode().splitlines()]:
        raise ValueError("Unexpected existing vault. Check ownership")
    elif credentials.lookup(item, owner) != value:
        raise ValueError("Existing vault differs. No rotation performed")
    helper = ROOT / "evaluation/scripts/credentials.sh"
    for args in (["provision", "--check"], ["provision"], ["verify"]):
        subprocess.run([str(helper), *args], check=True)
    if project_key(KEY).encode() != value or project_key(stage).encode() != value:
        raise ValueError("Unexpected key delivery. Inspect before continuing")
    stage.unlink()
    print("Verified private Ax3l key delivery and removed temporary staging file.")


if __name__ == "__main__":
    try:
        provision()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Check Ax3l project access and credential delivery: {error}")
