"""Build an offline Ax3l 6.x dashboard from checked reports and local Plotly.js."""

import argparse
from base64 import b64encode
import json
from pathlib import Path

from score_experiment import ROOT, TRIAL, current, experiment


def snapshot() -> list[dict]:
    history = []
    for name, example, label in (
        ("UC-05", "default-0.0.0", "Uniform replay"),
        ("UC-06-01", "uc06-01", "Newest terminal"),
        ("UC-06-03", "uc06-03", "Terminal and food"),
    ):
        report = json.loads((ROOT / example / "result.json").read_text())
        history.append(dict(id=name, label=label, **experiment([report])))
    history.append(dict(id="UC-06-04", label="Hamiltonian Sweep", **current()))
    for item, path in [(history[1], ROOT / "uc06-01"), (history[2], ROOT / "uc06-03"),
                       (history[3], TRIAL)]:
        usage = path / "usage.json"
        if usage.exists():
            item["tokens"] = json.loads(usage.read_text())["totals"]["total_tokens"]
    return history


def render(plotly: Path) -> str:
    template = (ROOT / "dashboard.html.in").read_text()
    for key, path in (("LOGO", ROOT.parent / "pages/images/ax3l.png"),
                      ("LANDSCAPE", ROOT / "assets/landscape.png")):
        template = template.replace(f"/*{key}*/", b64encode(path.read_bytes()).decode("ascii"))
    data = json.dumps(snapshot(), allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("/*HISTORY*/", data).replace("/*PLOTLY*/", plotly.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plotly", type=Path)
    args = parser.parse_args()
    if args.plotly is None:
        import plotly
        args.plotly = Path(plotly.__file__).parent / "package_data/plotly.min.js"
    print(render(args.plotly))
