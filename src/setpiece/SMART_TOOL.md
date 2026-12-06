---
smart_tool_format: 1
name: setpiece
version: 0.1.0
description: >-
  Produces self-contained interactive Cinematic 3D films and Scroll (scrollytelling) web essays for direct end-user viewing
use_cases:
  - Build a self-contained interactive Cinematic 3D/WebGL film with playback controls, procedural audio, and optional narration + subtitles
  - Build a reversible Scroll (scrollytelling) web essay combining visual plates, WebGL2 shader interstitials, and live DOM/SVG overlays
  - Produce a reviewable Production Study (art direction, Asset Manifest, seam storyboard, playable vertical slice) before full build
  - Run deterministic GPU-Chromium pre-gate checks and independent multi-lens vision review on interactive HTML pieces
platforms:
  - linux
  - macos
  - windows
requires:
  - name: node
    purpose: Runs the esbuild single-file bundler and Playwright GPU-Chromium pre-gate.
    install: https://nodejs.org/
  - name: playwright
    purpose: Drives GPU-enabled headless Chromium for `setpiece pregate` captures and smoke checks.
    install: https://playwright.dev/docs/intro
  - name: ffmpeg
    purpose: Extracts scrubbable WebP frame sequences from supplied video clips and converts audio.
    optional: true
    install: https://ffmpeg.org/download.html
  - name: amplifier-agent-provider-credentials
    purpose: >-
      Model provider credentials used by amplifier-agent (for instance GOOGLE_API_KEY or GEMINI_API_KEY
      for the default gemini/gemini-4-neon model, or ANTHROPIC_API_KEY / OPENAI_API_KEY). Without them,
      model-backed capabilities cannot run.
    optional: true
    install: https://github.com/microsoft/amplifier-agent/blob/main/docs/providers.md

---

Produces self-contained interactive Cinematic 3D films and Scroll (scrollytelling) web essays for direct end-user viewing.

**The library is the tool.** `setpiece.lib` holds every capability. The CLI is a thin wrapper over it, so anything you can do from the shell you can also do from Python.

## When to reach for it

- You want a self-contained **Cinematic** interactive 3D film (modular WebGL2/Three.js scenes, viewer playback/stepping controls, procedural WebAudio, optional narration + subtitles) or a reversible **Scroll** scrollytelling essay as one offline HTML file.
- You want a reviewable **Production Study** (`setpiece plan`) proving an original visual world and riskiest beat before committing to a full build.
- You want deterministic GPU-Chromium QA (`setpiece pregate`) and independent multi-lens vision review (`setpiece review`) returning ranked defects instead of brittle numeric scores.

## Before writing code

Read `setpiece <command> --help` before calling any capability. Start with `setpiece doctor` to confirm local prerequisites (`node`, `esbuild`, `playwright`, `pillow`). For best results, run `plan` -> inspect `study.html` and `assets.json` -> `realize` -> `revise`; direct one-shot `realize --form ... --brief ...` is supported for convenience and runs Gates 0-2 internally.

## Install

```bash
uv tool install "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece"
setpiece doctor
```

`[all]` installs `amplifier-agent` for model-backed capabilities. Drop `[all]` for deterministic commands (`manifest`, `doctor`, `validate-assets`, `build`, `pregate`) only.

## Assets, media adapters, and failure contract

Caller-supplied and `locked: true` slots in `assets.json` always win and are never overwritten. Unfilled `generate-plate` or `generate-narration` slots use optional configured adapters (Gemini or OpenAI) or hand back cleanly (`awaiting_assets` during `plan`, or exit 1 naming both remedies during `realize`). Results go to stdout, diagnostics to stderr; exit 1 on named failures, exit 2 on bad invocations.
