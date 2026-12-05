# Verification and Independent Review Contract - v1

Status: Approved (2026-12-04)
Relies on: `docs/00-vision.md`, `contracts/invocation.v1.md`, and `contracts/realization-and-forms.v1.md`.

**Who relies on this:** People deciding whether a build is ready to view or publish, calling agents gating follow-up work, and polish workers receiving actionable defect lists.

**The promise:** No deliverable is reported ready on code checks or a builder's self-assessment alone. Every build passes an automated GPU-Chromium pre-gate and an independent multi-lens vision review, retains its visual evidence, preserves prior human-approved passages against regressions, and states unverified aspects honestly.

## Commitments

1. **Free automated GPU-Chromium pre-gate (`setpiece pregate`) BEFORE any vision call.**
   Runs deterministically in headless Chromium with hardware/ANGLE WebGL2 enabled and fails fast if any check breaks:
   - **Zero runtime errors:** 0 `pageerror`s, 0 `console.error`s, 0 WebGL shader compile/link errors, and 0 external network requests.
   - **Luminance and NaN sentinel:** measures mean/min/max luminance across every sampled beat/position to catch accidental black frames, NaN reflection mips, or whiteouts immediately.
   - **Camera-projected bounds check (when exposed):** projects 3D text/subject bounding boxes through the live camera to detect clipping or prop occlusion deterministically.
   - **Reverse and jump determinism:** seeks out of order and back to sampled checkpoints; requires PNG mean pixel diff `<= 2/255` (bit-exact `0/255` target for Scroll).
   - **Interactive, narration, and fallback smoke checks:** verifies start-gate dismissal, keyboard controls (`ArrowRight`, `Space`, `ArrowLeft`, `O`, `M`, `A`, plus `C` subtitles and `N` presenter notes when enabled), any interactive widgets (such as a split divider), `prefers-reduced-motion: reduce`, `390x844` portrait rendering, and reports final bundle size (checking against an optional caller-supplied size target only when provided). When Cinematic narration is enabled, also verifies embedded narration clips decode cleanly, `C` toggles subtitles inside their reserved safe zone, and rapid stepping produces zero overlapping voice tracks.

2. **Four-lens visual capture suite (retained in `<project>/review/`).**
   `pregate` produces four standardized visual artifacts so reviewers never rely on a single noisy metric:
   - **Desktop full-run contact sheets (`1280x720`, WITH typography visible):** evenly spaced frames scaled to piece length (covering every scene/chapter, including any closing hold or colophon).
   - **Dense transition strips:** 8-10 frames per seam (`0.2 s` step for Cinematic; fine progress step across every interstitial for Scroll) to expose pops, ghosting, near-plane clips, or choppy wipes.
   - **True-aspect mobile portrait sheet (`390x844`):** tiled strictly at native portrait aspect ratio (`260x562` tiles, NEVER stretched into 16:9 tiles) so aspect distortion is never fabricated.
   - **Interactive UI snapshots (Cinematic):** live start gate, scene overview modal (`O`) showing real thumbnails, and subtitle safe-zone / optional presenter-notes overlays when enabled.

3. **Independent director vision review (`setpiece review`).**
   - Uses a fresh, independent reviewer session (separate from the builder's session and prompt) via `Intelligence` (`AgentRequest.images`), optionally on a distinct `<provider>/<model>` (`review_model`).
   - Evaluates **literal rendering first** ("what is actually visible on screen"), then judges against the Production Study and craft bar: lighting and materials, typography scale/contrast/safe zones, negative space (zero muddy scrims), seam continuity, late-act craft retention, portrait framing, subtitle clearance (when narration is enabled), and fact/quote fidelity when `fact-sheet.md` is present (factual/hybrid mode).
   - Never collapses a motion piece solely into a single text-hidden still-frame score (which penalizes deliberate reading holds and hides motion). Reports concrete per-frame defects ranked by impact alongside a clear pass/polish verdict.

4. **Baseline regression protection.**
   - When revising an existing piece (`setpiece revise`), `review` compares the new captures against **both** the immediately preceding build **and** the last version the human approved/preferred (when recorded), preventing fixes from silently regressing approved passages (such as reintroducing sidebars or degrading an approved scene).

5. **Configurable polish loop and plateau honesty.**
   - Default `realize` workflow runs: build -> `pregate` -> independent `review` -> **default 1 targeted director polish pass** (`revise`, skipped early if review passes cleanly, or configurable by the caller via `max_revisions` / explicit `setpiece revise` calls) -> final `pregate` + `review`.
   - If a structural limit (such as needing real video frames for organic metamorphosis, a 3D prop asset, or human creative direction) prevents further gains, Setpiece stops and reports the exact remaining weaknesses honestly instead of spending unbounded rounds on a plateau.

6. **Honest verification boundaries (never overclaim).**
   - Automated and vision checks verify **rendered frames, transitions, determinism, controls, subtitle safe zones, narration decode/non-overlap, and offline execution**.
   - They do **not** establish subjective audio mix quality, voice cadence/feel (human ears), live trackpad scroll feel, or rendering inside a specific third-party host Canvas sandbox until observed there. Every completion report separates what was verified from what still awaits human playback/listening.

## Check

- Inject a deliberate WebGL shader syntax error or black frame into a test scene: `setpiece pregate` fails non-zero before invoking any vision model and names the failing beat/shader.
- Inject a deliberate text-over-subject collision or portrait crop bug: `setpiece review` identifies the specific frame ID and concrete defect in its structured output.
- Verify portrait contact sheets programmatically: tile aspect ratio matches `390 / 844` within `1%`.
- Verify narrated Cinematic playback checks: rapid `ArrowRight`/`ArrowLeft` stepping triggers zero overlapping voice tracks and `C` toggles subtitles cleanly.
- Verify a completed run report: explicitly lists automated results, vision review findings/fixes, remaining weaknesses, and unverified live-playback/audio boundaries.

## Left Open

- Exact vision prompt wording and optional rubric calibration across model providers.
- Future optional offline audio render + MP4 preview muxing (`ffmpeg`) to make listening checks easier for humans during review.
