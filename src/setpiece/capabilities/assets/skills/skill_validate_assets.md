Validates a Setpiece project's `assets.json` manifest and all referenced files on disk (schema, file existence, SHA-256 hashes, image decoding/resolution, audio extensions, frame sequences, and normalized `[0, 1]` anchor coordinates). Runs with zero model credentials configured.

## Arguments

- `PROJECT`: path to a Setpiece project directory containing `assets.json`, or direct path to `assets.json`.
- `--require-complete`: fail if any required non-optional slot is still unassigned on disk.
- `--json`: emit the structured `AssetValidationReport` JSON.

## Result

Returns an `AssetValidationReport` listing total/locked/verified counts, `missing_required` slot IDs, and concrete `AssetValidationIssue` entries with remedies.

## Example

```bash
setpiece validate-assets ./my-project
setpiece validate-assets ./my-project --require-complete --json
```
