Bundles a Setpiece project's modular `src/` (JavaScript/TypeScript, CSS, embedded media, and HTML template) via `esbuild` into one self-contained, zero-network single-file HTML artifact. Runs deterministically with no model credentials configured.

## Arguments

- `PROJECT`: path to the Setpiece project directory containing `src/` (or `index.html`).
- `--output PATH`: explicit path for the output HTML file (defaults to `<PROJECT>/<project-name>.html`).
- `--form TEXT`: optional form override (`cinematic` or `scroll`); auto-detected otherwise.
- `--target-bytes INT`: optional caller-specified bundle size target in bytes (never imposed by default).
- `--json`: emit the structured `BuildReport` JSON.

## Result

Returns a `BuildReport` with `output_path`, `bytes`, `sha256`, `form`, `external_urls` (must be empty), and any non-blocking `advisories` (such as exceeding 8 MB for host Canvas compatibility).

## Example

```bash
setpiece build ./my-project --output ./my-project/piece.html --json
```
