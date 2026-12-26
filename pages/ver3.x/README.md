# Ax3l 3.x on Neuromancer

[Read the experiment and browse the guides](https://ax3l.osoyalce.com/ver3.x/).

The Pages workflow builds this directory separately into `_site/ver3.x/`.
Keep guide links and assets relative to the archive's `/ver3.x` base URL.
The archive uses the shared Bear & Moose theme and its own copy of the
Ax3l mark. The original guide content, screenshots and supporting files
come from [v3.1.1](https://github.com/NadimGhaznavi/ax3l/tree/v3.1.1).
The [repository README](pages/repository-readme.md) preserves the test
instructions linked from the coding guidelines.

The retrospective uses the December 26 captures from
`pages/images/neuromancer/` in the main site. The diagram follows the
accepted scores and fresh baselines for runs 3000, 3062, 3127, 6035,
6099 and 6167 in the [release data](https://github.com/NadimGhaznavi/ax3l/releases/tag/v3.1.1).
The arrows show the order of those runs. Other trials occurred in between.
Use the archived `neuromancer.sql` to check the settings and scores.

To regenerate the diagram from the repository root, choose a fresh output
path and review the result before replacing `pages/images/neuromancer/two-paths.svg`
in this archive.

```sh
python3 -B .agents/skills/bmforge-graphics/scripts/compose.py \
  diagrams/neuromancer.en.svg --project "Ax3l 3.x" \
  --logo pages/ver3.x/pages/images/ax3l-mark.png --output tmp/two-paths.svg
```
