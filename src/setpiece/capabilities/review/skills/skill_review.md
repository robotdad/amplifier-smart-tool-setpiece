Runs an independent multi-lens director vision review over `setpiece pregate` contact sheets (desktop with type, dense seam strips, true-aspect `390x844` portrait, `?notext=1` qualitative lens, and optional human-approved passage baselines). Outputs a ranked, concrete defect list without numeric or pass/fail vision scores. Model-backed.

## Arguments

- `HTML_PATH`: path to the built HTML deliverable (reads `<review-dir>/pregate-report.json` or runs `pregate` first if absent).
- `--review-dir PATH`: directory holding `pregate-report.json` and contact sheets.
- `--project PATH`: project directory holding `treatment.md` and `fact-sheet.md` (defaults to HTML parent directory).
- `--agent-provider TEXT`: agent provider (`amplifier-agent`).
- `--model TEXT`: `<provider>/<model>` override (defaults to `gemini/gemini-4-neon`).
- `--review-model TEXT`: optional distinct `<provider>/<model>` specifically for independent vision review.
- `--reasoning-effort TEXT`: reasoning effort (`low`, `medium`, `high`, `xhigh`, `max`).
- `--json`: emit the structured `ReviewReport` JSON.

## Result

Returns a `ReviewReport` containing `defects` (ranked concrete `DefectItem` entries), `notext_story_summary`, `strengths`, `structural_limits`, `baseline_comparisons`, and honest `unverified_boundaries`.

## Example

```bash
setpiece review ./my-project/piece.html --review-model anthropic/claude-opus-5-5 --json
```
