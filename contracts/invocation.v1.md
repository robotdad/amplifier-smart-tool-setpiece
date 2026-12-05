# Invocation and Provider Boundary Contract - v1

Status: Approved (2026-12-04)
Relies on: `docs/00-vision.md` and the Amplifier Smart Tools Specification.

**Who relies on this:** People, calling agents, upstream storyboard or media workflows, host applications, and scripts invoking `setpiece.lib` or the `setpiece` CLI.

**The promise:** Setpiece behaves as a standalone library-first Smart Tool whose deterministic checks run with zero credentials, whose model-backed work is explicit and resumable, and whose agent and media-generation boundaries never trap the caller in a single vendor or hidden workaround.

## Commitments

1. **Library-first surface (`setpiece.lib`).**
   Every capability lives in `setpiece.lib` as typed Python functions returning structured models. Model-backed functions are `async def` and cancel cleanly when interrupted. The `setpiece` CLI is a thin wrapper over `setpiece.lib` that adds only argument parsing, file-path loading, readable stdout, `--json` output, stderr diagnostics, and non-zero exit on failure.

2. **Self-description as an Agent Skill.**
   - `setpiece -h` and `setpiece <capability> -h` print terse scannable summaries.
   - `setpiece --help` and `setpiece <capability> --help` print the full Agent Skill from the library (carrying `Skill directory`, `Repository`, `Version`, when to reach for it, arguments, return shape, and whether the capability is deterministic or model-backed).
   - `setpiece -V` and `setpiece --version` print the exact version from `SMART_TOOL.md` and `pyproject.toml` and exit 0.
   - `skills/setpiece/SKILL.md` ships as a thin discovery router pointing to `--help`.

3. **Explicit split between deterministic and model-backed capabilities.**
   v1 capability surface (exact signatures live in `docs/01-library.md`):

   ```text
   Deterministic (zero model credentials required; never refuses to load):
   - manifest        Print the tool manifest as JSON.
   - doctor          Verify local prerequisites (Node, Playwright/Chromium GPU, esbuild, ffmpeg, Python math libs) and report exact install remedies.
   - validate-assets Check supplied files against a project's assets.json (resolution, aspect, negative-space metadata, size budget, SHA-256).
   - build           Bundle a project's src/ and assets into a self-contained single-file HTML deliverable.
   - pregate         Run GPU-Chromium automated QA (page/WebGL errors, luminance/NaN floor, camera bounds, reverse determinism, size, portrait smoke) and emit contact sheets/strips.

   Model-backed (explicitly marked; accept agent_provider, model, reasoning_effort):
   - plan            Produce a Gate 0-2 Production Study (fact sheet, art-direction brief, assets.json, seam storyboard, and playable 2-beat vertical slice).
   - realize         Build the full Cinematic or Scroll deliverable from an existing Production Study, OR from a direct brief/storyboard (running Gates 0-2 internally without pausing).
   - review          Run an independent multi-lens vision review against craft criteria and an optional baseline cut, returning a structured defect list.
   - revise          Execute one targeted polish pass against a concrete defect list and re-verify.
   ```

   - **One-shot `realize` accountability:** Because callers will often ask for a finished piece in one shot, `realize` supports starting from a direct brief or storyboard by running Gates 0-2 internally (still producing `fact-sheet.md`, `treatment.md`, `assets.json`, `seams.md`, and proving the vertical slice before full build) rather than bypassing planning discipline. Help text and results note candidly that one-shotting is supported for convenience, while planning and iterating with `plan` -> `realize` -> `revise` produces stronger creative outcomes.

4. **Flexible inputs without mandatory gatekeepers.**
   Callers pass data directly to `setpiece.lib` (CLI may read files on disk into that payload):
   - A raw topic, brief, or source bundle (research files, quotes, constraints), OR
   - Any caller-supplied upstream storyboard or outline via a clean, tool-agnostic JSON/directory handoff schema (ordered beats, copy, verified facts/citations, visual intent, and supplied media), regardless of what tool produced it.
   Setpiece never mandates a specific upstream storyboarding tool.

5. **Agent provider and media-generation boundaries.**
   - **Agent harness (`Intelligence`):** Model-backed capabilities run through `setpiece.intelligence.interface.Intelligence`, never calling an LLM SDK directly. Setpiece ships with `amplifier-agent` plus `skills/setpiece/SKILL.md`, which routes `<provider>/<model>` across configured LLM providers per run and natively supports multimodal vision inspection via `AgentRequest.images`.
   - **Optional independent `review_model`:** `review` and `realize` accept an optional `review_model` (`<provider>/<model>`) so callers can run independent vision review on a distinct model or provider from the builder (defaulting to the active model when omitted).
   - **Raster image generation and Cinematic narration (dual path):** Because an agent harness does not bundle universal raster image or speech synthesis tools, Setpiece supports **both** caller-supplied assets and optional pluggable `ImageBackend` / `NarrationBackend` adapters with strict precedence:
     1. **Caller-supplied / locked assets in `assets.json` always win.** Any calling agent, human creator, or external media tool (a host image tool, illustration/motion tool, local image model, TTS/voice tool, or recorded audio) can populate slots before `plan` resume or `realize`. Setpiece validates them and never overwrites locked slots.
     2. **Optional pluggable `ImageBackend` and `NarrationBackend` adapters (standalone convenience).** When a slot is marked `generate` and not supplied by the caller, Setpiece invokes a configured adapter (e.g. OpenAI, Gemini, or a caller-injected Python callable) to generate plates or Cinematic narration audio + subtitle timing.
     3. **Clean caller handoff during `plan` and loud failure during `realize`:**
        - During `plan`, if required vertical-slice plates (or requested narration) are neither supplied nor backed by a configured adapter, `plan` writes `fact-sheet.md`, `treatment.md`, `seams.md`, and `assets.json` (with exact prompts and specs) and returns an explicit `awaiting_assets` outcome naming the needed slots so the calling agent can supply/lock them and re-run `plan` to complete `study.html`.
        - During `realize`, if required plates or requested narration are neither supplied nor backed by a configured adapter, Setpiece fails loudly (non-zero CLI exit / `SetpieceError`) naming both remedies: populate the listed `assets.json` slots OR configure the corresponding backend credential/adapter. It never silently substitutes crude placeholder graphics or drops requested narration without failing.

6. **Workspace hygiene and non-interactive safety.**
   - Setpiece never writes inside its installed package tree and never scatters files in an unrequested working directory.
   - Project state, `assets.json`, `src/`, `review/` sheets, and deliverables live inside one caller-named project directory; per-user session state lives in the platform state directory.
   - Invoked with stdin closed, every capability completes or fails loudly; it never hangs waiting on interactive prompts.

## Check

- Run `setpiece manifest`, `setpiece doctor`, `setpiece validate-assets`, `setpiece build`, and `setpiece pregate` in an environment with all LLM and image API keys unset: every deterministic command loads and executes cleanly.
- Invoke `setpiece plan` with no configured LLM provider: fails non-zero with a concrete remedy naming the missing credential or provider configuration.
- Invoke `setpiece plan` on a Scroll brief with no `ImageBackend` configured: writes `fact-sheet.md`, `treatment.md`, `seams.md`, and `assets.json` with exact slice prompts and returns `awaiting_assets` naming the unfilled slots.
- Invoke `setpiece realize` on a Scroll plan with unfilled image slots and no `ImageBackend`: fails loudly naming both the caller-supplied `assets.json` path and `ImageBackend` configuration, writing no degraded placeholder deliverable.
- Invoke `setpiece realize` with a direct brief (no prior `plan`): runs Gates 0-2 internally and emits `fact-sheet.md`, `treatment.md`, `assets.json`, and `seams.md` alongside the finished deliverable.
- Run the Smart Tools conformance kit against an installed package outside the source checkout: all current rules pass.

## Left Open

- **Exact storyboard handoff field extensions:** additional optional metadata keys in the tool-agnostic storyboard JSON beyond ordered beats, copy, verified facts, visual intent, and media references.
