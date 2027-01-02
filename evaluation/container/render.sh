#!/bin/bash
# Run from the Ax3l root. Only dashboard inputs are copied to Neuromancer.
set -euo pipefail
root=${1:?Supply the private UC-06-04 directory on Neuromancer}
[[ $root =~ ^/var/tmp/ax3l6-uc0604\.[a-zA-Z0-9]+$ ]] || exit 2
plotly=$(.venv/bin/python -B -c 'from pathlib import Path; import plotly; print(Path(plotly.__file__).parent / "package_data")')
ssh -o BatchMode=yes neuromancer "cd $root && mkdir -p dashboard pages/images"
tar -cf - pages/images/ax3l.png | ssh -o BatchMode=yes neuromancer "cd $root && tar -xf -"
tar -C evaluation -cf - container/dashboard.sh | ssh -o BatchMode=yes neuromancer "cd $root && tar --strip-components=1 -xf -"
(cd evaluation && tar -cf - build_dashboard.py score_experiment.py dashboard.html.in assets/landscape.png \
    default-0.0.0/result.json uc06-0{1,3}/{result,usage}.json \
    uc06-04/{config,defaults,usage}.json uc06-04/{model,replay,training}.py uc06-04/runs/*.json \
    -C "$plotly" plotly.min.js) | ssh -o BatchMode=yes neuromancer "cd $root/dashboard && tar -xf -"
mkdir -p tmp
ssh -o BatchMode=yes neuromancer "cd $root && sh dashboard.sh && cat web/index.html" > tmp/ax3l6-dashboard.tmp
mv tmp/ax3l6-dashboard.tmp tmp/ax3l6-dashboard.html
