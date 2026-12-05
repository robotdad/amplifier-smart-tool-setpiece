Runs one targeted director polish pass over a Setpiece project against a ranked defect list from `setpiece review`, strictly preserving caller-locked assets in `assets.json` and checking human-approved passage baselines. Rebuilds, re-runs `pregate`, re-runs independent `review`, and flags explicit plateau detection if the same passages remain defective. Model-backed.

## Arguments

- `PROJECT`: path to the Setpiece project directory.
- `DELIVERABLE`: path to the built HTML deliverable to update.
- `--review-json PATH`: path to a saved `ReviewReport` JSON (if omitted, runs `review` first).
- `--form TEXT`: optional form override (`cinematic` or `scroll`).
- `--target-bytes INT`: optional caller-specified bundle size target in bytes.
- `--agent-provider TEXT`: agent provider (`amplifier-agent`).
- `--model TEXT`: `<provider>/<model>` override (defaults to `gemini/gemini-4-neon`).
- `--review-model TEXT`: optional distinct `<provider>/<model>` for post-revision independent review.
- `--reasoning-effort TEXT`: reasoning effort (`low`, `medium`, `high`, `xhigh`, `max`).
- `--json`: emit the structured `ReviseReport` JSON.

## Result

Returns a `ReviseReport` with `deliverable_path`, `addressed_passages`, `remaining_defects`, `plateau_detected`, `plateau_reason`, `pregate`, and `review`.

## Example

```bash
setpiece revise ./my-project ./my-project/piece.html --json
```
