Checks local prerequisites needed for Setpiece's deterministic build and GPU-Chromium pre-gate workflows (`node`, `esbuild`, `playwright`, `pillow`, plus optional `ffmpeg` and `amplifier-agent`). Runs with zero model credentials configured.

## Arguments

- `--json`: emit the structured `DoctorReport` JSON instead of a readable summary.

## Result

Returns a `DoctorReport` with `ok` (true when all required prerequisites are present) and one `ToolCheck` per dependency naming its availability, resolved path/version, purpose, and exact remedy if missing.

## Example

```bash
setpiece doctor
setpiece doctor --json
```
