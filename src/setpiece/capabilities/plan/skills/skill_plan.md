Produces a Gate 0-2 Production Study before commissioning a full build: grounding/fact sheet (`fact-sheet.md`), original art-direction brief (`treatment.md`), open caller-editable Asset Manifest (`assets.json`), `Exit -> 50% Midpoint -> Entry` seam storyboard (`seams.md`), and a playable vertical slice (`study.html`) proving the riskiest beat + live seam. If required Scroll plates or requested narration are neither supplied in `assets.json` nor backed by a configured media adapter, stops cleanly with `status: awaiting_assets` so the caller can supply/lock them and re-run `plan`. Model-backed.

## Arguments

- `PROJECT`: directory where the Production Study files will be written (or resumed).
- `--form TEXT`: required target form (`cinematic` or `scroll`).
- `--brief TEXT`: topic or creative brief string (or supply `--brief-file` / `--storyboard`).
- `--brief-file PATH`: path to a text/Markdown brief file.
- `--storyboard PATH`: optional path to a tool-agnostic `StoryboardHandoff` JSON file.
- `--grounding TEXT`: grounding mode (`factual`, `hybrid`, or `creative`; default `factual`).
- `--narration`: enable optional narration + synchronized subtitles (Cinematic only).
- `--slice-beats INT`: number of beats in the playable vertical slice (default `2`, always including the riskiest beat).
- `--agent-provider TEXT`: agent provider (`amplifier-agent`).
- `--model TEXT`: `<provider>/<model>` override (defaults to `gemini/gemini-4-neon`).
- `--review-model TEXT`: optional distinct `<provider>/<model>` for independent vertical-slice vision review.
- `--reasoning-effort TEXT`: reasoning effort (`low`, `medium`, `high`, `xhigh`, `max`).
- `--json`: emit the structured `PlanReport` JSON.

## Result

Returns a `PlanReport` with `status`:
- `ready`: `study_html_path`, `pregate` (`ok: true`), and `review` (zero `critical` defects).
- `needs_revision`: `study_html_path` was built, but `pregate` failed or independent `review` reported `critical` defects (`critical_defect_count > 0`); run `setpiece revise` before `realize`.
- `awaiting_assets`: lists `awaiting_asset_ids` and exact next step so the caller can supply/lock missing assets and re-run `plan`.

## Writing a good brief

Keep `--brief` / `--brief-file` story-first and concise:
- **Include:** the subject's core intuition and story beats, audience and tone, visual world / art direction, verbatim excerpts or caller-supplied facts, and what feels like the riskiest visual moment.
- **Leave out:** Setpiece's own delivery/QA mechanics (`study.html`, offline single-file HTML, reduced motion, deterministic seeking, portrait layout, `window.__*` hooks, absolute filesystem paths, CLI flags, or revision budgets) — Setpiece enforces those automatically at the tool layer.
- **Don't over-caveat or suppress plates:** avoid long walls of negative disclaimers (*"do not falsely claim..."*), and do **not** tell Setpiece to skip generated plates unless the user explicitly asked for procedural-only artwork (Scroll pieces rely on generated plates for rich visual worlds).
- Briefs that leak raw local filesystem paths, `window.__*` hooks, or CLI flags are rejected with a `brief-plumbing-leak` error so you can pass those options via CLI flags instead.

## Example

```bash
setpiece plan ./my-story --form scroll --brief "Explain how ocean tides work through harbor architecture" --json
```
