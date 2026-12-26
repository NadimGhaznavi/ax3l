"""Refresh the Ax3l 6.x reading copy from a reviewed Snake Lab commit.

Run with Snake Lab's venv/bin/python scripts/sync-snake-up.py CHECKOUT COMMIT.
Commit pages/ver6.x along with any navigation changes. Jekyll builds on GitHub.
"""
from importlib.metadata import distribution
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import bmuml


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "pages/ver6.x"
PAGES = ["README", "UC-001", "UC-002", "UC-003", "UC-004",
         "iterations", "analysis", "design", "deployment", "tests"]
PREFIX = "/ver6.x/"
SOURCE = "https://github.com/NadimGhaznavi/snake-lab/blob/"


def route(name):
    return PREFIX if name == "README" else PREFIX + name.lower() + "/"


def guide(name, source, commit):
    def link(match):
        path, anchor = match.groups()
        if path.startswith("../../"):
            return "](" + SOURCE + commit + "/" + path[6:] + anchor + ")"
        key = Path(path).stem
        if key not in PAGES:
            raise ValueError(f"Review unexpected link {path}")
        return "]({{ '" + route(key) + "' | relative_url }}" + anchor + ")"

    def diagram(match):
        view = json.loads(match[1])
        data = json.dumps(view, ensure_ascii=False).replace("<", "\\u003c")
        return ('<div class="up-diagram" id="model"></div>\n'
                '<div class="up-jump" aria-live="polite">Select an element to follow its links. '
                'Use the arrow keys and Enter to navigate by keyboard.</div>\n'
                '<script type="application/json" id="up-data">' + data + '</script>')

    title, body = source.split("\n", 1)
    title = title.removeprefix("# ")
    if name == "README":
        title = "Ax3l 6.x · Snake Lab Server"
        body = body.replace("**Unified Process · Inception · Draft for review**",
                            "Ax3l 6.x will ask Astra 6.3 to propose Python for Snake Lab experiments. "
                            "These Unified Process documents describe the independent simulation service.")
    # Replace repository navigation with the site's common reading order.
    body = re.sub(r"^\[.*\]\(.*$", "", body, count=1, flags=re.M)
    body = re.sub(r"\]\(([^)#]+)(#[^)]+|)\)", link, body)
    body = re.sub(r"```json bmuml\n(.*?)\n```", diagram, body, flags=re.S)
    if 'class="up-diagram"' in body:
        body += "\n\n{% include ver6-viewer.html %}\n"
    if name == "README":
        # Put the interactive entry point ahead of the text-only use case index.
        start = body.index('<div class="up-diagram"')
        end = body.index("</script>", start) + len("</script>")
        view = body[start:end]
        body = (body[:start] + body[end:]).replace("## System boundary", view + "\n\n## System boundary")
    return f"""---
title: {json.dumps(title, ensure_ascii=False)}
layout: single
lang: en
locale: en-US
language_name: English
translation_key: ax3l-ver6-{name.lower()}
permalink: {route(name)}
description: "Snake Lab Server and Ax3l 6.x · Unified Process draft for review"
---
{{% include ver6-nav.html %}}

{body.strip()}

---

[Ax3l home]({{{{ '/' | relative_url }}}}) · [UP overview]({{{{ '/ver6.x/' | relative_url }}}}) · [Source at {commit[:7]}]({SOURCE}{commit}/docs/up/{name}.md)
"""


def refresh(checkout, ref):
    def git(*args):
        return subprocess.check_output(["git", "-C", checkout, *args], text=True)

    commit = git("rev-parse", "--verify", ref + "^{commit}").strip()
    if bmuml.__version__ != "1.4.0":
        raise ValueError("Review the viewer integration before changing BMUml 1.4.0")
    pages = {}
    for name in PAGES:
        source = git("show", f"{commit}:docs/up/{name}.md")
        pages["index" if name == "README" else name.lower()] = guide(name, source, commit)
    assets = DEST / "viewer"
    assets.mkdir(parents=True, exist_ok=True)
    for name, content in pages.items():
        (DEST / (name + ".md")).write_text(content, encoding="utf-8")
    for path in (bmuml.STYLESHEET, *bmuml.SCRIPTS):
        shutil.copyfile(path, assets / path.name)
    shutil.copyfile(bmuml.ASSET_DIR / "vendor/cytoscape-LICENSE", assets / "cytoscape-license.txt")
    package = distribution("bmuml")
    license_file = next(f for f in package.files if str(f).endswith(".dist-info/licenses/LICENSE"))
    shutil.copyfile(package.locate_file(license_file), assets / "bmuml-license.txt")
    print(f"Prepared {len(pages)} pages from {commit}")


if __name__ == "__main__":
    refresh(*sys.argv[1:])
