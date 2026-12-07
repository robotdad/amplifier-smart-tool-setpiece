Builds a complete, self-contained Cinematic or Scroll single-file HTML deliverable from an existing Production Study OR directly from a brief/storyboard (running Gates 0-2 internally with `study_approval: internal_one_shot`). Strictly preserves caller-locked assets in `assets.json`, fails loudly naming both remedies if required plates or requested narration are missing, runs `build`, GPU-Chromium `pregate`, independent multi-lens vision `review`, and a configurable director polish loop (`--max-revisions`, default `1`, stopping early on clean review or explicit plateau). Note: one-shotting is supported for convenience, while planning and iterating with `plan` -> `realize` -> `revise` produces stronger creative outcomes. Model-backed.

## Arguments

- `PROJECT`: path to the Setpiece project directory.
- `--form TEXT`: `cinematic` or `scroll` (required for direct one-shot without an existing Production Study).
- `--brief TEXT`: topic or creative brief string for direct one-shot mode.
- `--brief-file PATH`: path to a text/Markdown brief file.
- `--storyboard PATH`: optional path to a tool-agnostic `StoryboardHandoff` JSON file.
- `--grounding TEXT`: grounding mode (`factual`, `hybrid`, or `creative`; default `factual`).
- `--narration`: enable optional narration + synchronized subtitles (Cinematic only).
- `--output PATH`: output HTML path (defaults to `<PROJECT>/<project-name>.html`).
- `--target-bytes INT`: optional caller-specified bundle size target in bytes.
- `--max-revisions INT`: maximum director polish passes after initial build (default `1`).
- `--approved-study`: mark an existing Production Study as explicitly human-approved (never set automatically in one-shot mode).
- `--agent-provider TEXT`: agent provider (`amplifier-agent`).
- `--model TEXT`: `<provider>/<model>` override (defaults to `gemini/gemini-4-neon`).
- `--review-model TEXT`: optional distinct `<provider>/<model>` for independent vision review.
- `--reasoning-effort TEXT`: reasoning effort (`low`, `medium`, `high`, `xhigh`, `max`).
- `--json`: emit the structured `RealizeReport` JSON.

## Result

Returns a `RealizeReport` with `deliverable_path`, `bytes`, `sha256`, `study_approval`, `revisions_run`, `stopped_on_plateau`, `build`, `pregate`, `review`, `remaining_weaknesses`, and honest `unverified_boundaries`.

## Writing a good brief (direct one-shot mode)

Keep `--brief` / `--brief-file` story-first and concise: describe the core intuition, audience, tone, visual direction, key facts/excerpts, and riskiest visual moment. Leave out Setpiece's own runtime/QA contract (`study.html`, offline HTML, reduced motion, deterministic seeking, `window.__*` hooks, absolute file paths, CLI flags), walls of negative disclaimers, and anti-plate restrictions unless the user explicitly requested procedural-only art.

## Example

```bash
setpiece realize ./my-story --approved-study --json
setpiece realize ./quick-piece --form cinematic --brief "How prime numbers hide harmonic waves" --max-revisions 1 --json
```
