Runs Setpiece's deterministic GPU-Chromium pre-gate on a built single-file HTML deliverable BEFORE any vision model call: checks zero page/console/WebGL errors, zero external network requests, luminance and low-information sentinels, fine-step pop and static-run scans, `window.__textAt` quote/overlap checks, reverse seek determinism, offline audio measurement (when exposed), reduced-motion fallback, and emits multi-lens contact sheets (desktop, dense transition strips, `?notext=1` diagnostic, and true-aspect `390x844` portrait). Runs with zero model credentials configured.

## Arguments

- `HTML_PATH`: path to the standalone HTML deliverable to inspect.
- `--review-dir PATH`: directory where contact sheets, strips, and `pregate-report.json` are written (defaults to `<html-parent>/review`).
- `--form TEXT`: optional form override (`cinematic` or `scroll`); auto-detected otherwise.
- `--fact-sheet PATH`: optional path to `fact-sheet.md` for post-build verbatim quote verification (defaults to sibling `fact-sheet.md` if present).
- `--target-bytes INT`: optional caller-specified bundle size target in bytes.
- `--json`: emit the structured `PregateReport` JSON.

## Result

Returns a `PregateReport` with `ok`, concrete `failures`, `advisories`, determinism/audio/portrait checks, and paths to all retained contact sheets in `artifacts`.

## Example

```bash
setpiece pregate ./my-project/piece.html --json
```
