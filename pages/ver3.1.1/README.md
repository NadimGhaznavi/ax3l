# Version 3.1.1 website archive

This directory contains the GitHub Pages source from Ax3l release `v3.1.1`
(commit `8d2dcb6307028e8c55fd0b7369ac0f96576ecfeb`, October 20, 2026).
The website is published at `/ver3.1.1/`.

The Pages workflow builds the current website first, excluding this source
directory, then builds this directory separately into `_site/ver3.1.1/`.
The archive owns its configuration, custom include, pages, images, and supporting
files. Its theme is pinned to the revision available at release time;
Jekyll copies the theme assets into the archive's own `assets/` directory.
Do not point archive links or assets at files in the current website.

Release text and images are preserved. Internal links use this archive's
`baseurl` and trailing-slash page paths. The release's repository README is
published as [Repository README](pages/repository-readme.md), preserving the
test instructions linked from the coding guidelines. Two protocol references
in the SnakeLab integration page point to the external SnakeLab website;
those documents were absent from the Ax3l release. Other external links retain
their release destinations.

To preview with the GitHub Pages Ruby dependencies installed, run from the
repository root:

```sh
github-pages build --source pages/ver3.1.1 --destination tmp/archived-site/ver3.1.1
python3 -m http.server 8000 --directory tmp/archived-site
```

Open `http://localhost:8000/ver3.1.1/`. The archive should also work when served
alone this way, without any files from the current website.
