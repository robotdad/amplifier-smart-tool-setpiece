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

Returns a `PlanReport` (`status: ready` with `study_html_path`, `pregate`, and `review`, OR `status: awaiting_assets` listing `awaiting_asset_ids` and exact next step).

## Example

```bash
setpiece plan ./my-story --form scroll --brief "Explain how ocean tides work through harbor architecture" --json
```
