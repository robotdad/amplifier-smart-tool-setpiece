# Setpiece Website

This repository's GitHub Pages site uses the Amplifier Smart Tools v0.3.0 family theme (`site/theme/`).
Page content lives in `site/site.yaml`, and hosted standalone showcase pieces live in `site/showcase/`.

## Build and preview locally

```bash
python3 -m venv .work/site-venv
.work/site-venv/bin/python -m pip install -r site/requirements.txt
.work/site-venv/bin/python site/theme/build.py
python3 -m http.server 8000 --directory _site --bind 127.0.0.1
```

Open `http://127.0.0.1:8000`. Generated output lives in `_site/` (gitignored).

## GitHub Pages

`.github/workflows/website.yml` builds and publishes `_site/` to GitHub Pages on pushes to `main` touching `site/`, `src/setpiece/SMART_TOOL.md`, `smart-tool.json`, or the workflow. Enable GitHub Pages in repository settings with **GitHub Actions** as the source.
