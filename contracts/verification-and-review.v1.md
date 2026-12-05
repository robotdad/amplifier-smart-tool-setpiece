# Verification and Independent Review Contract - v1

Status: DRAFT AMENDMENT (pending sign-off; approved baseline: f4709ee)
Relies on: `docs/00-vision.md`, `contracts/invocation.v1.md`, and `contracts/realization-and-forms.v1.md`.

**Who relies on this:** People deciding whether a build is ready to view or publish, calling agents gating follow-up work, and polish workers receiving actionable defect lists.

**The promise:** No deliverable is reported ready on code checks or a builder's self-assessment alone. Every build passes an automated GPU-Chromium pre-gate and an independent multi-lens vision review, retains its visual evidence, preserves prior human-approved passages against regressions, and states unverified aspects honestly.

## Commitments

1. **Free automated GPU-Chromium pre-gate (`setpiece pregate`) BEFORE any vision call.**
   Runs deterministically in headless Chromium with hardware/ANGLE WebGL2 enabled and fails fast if any check breaks:
   - **Zero runtime errors:** 0 `pageerror`s, 0 `console.error`s, 0 WebGL shader compile/link errors, and 0 external network requests.
   - **Luminance, NaN, and low-information sentinels:** measures luminance and visual variance/entropy across every sampled beat/position to catch accidental black frames, NaN reflection mips, whiteouts, and near-empty low-information frames.
   - **Fine-step motion and pop scan:** scans frame-to-frame pixel differences across motion spans to flag sudden pops/blanks and unintended static runs (excluding declared Scroll reading holds).
   - **Text, hold-time, and bounds checks (`window.__textAt` + optional `proj`):** deterministically checks active on-screen strings and bounding boxes against `fact-sheet.md` (when present in factual/hybrid mode), checks minimum readable hold time, and catches text-vs-text or text-vs-subject overlap and 3D clipping.
   - **Reverse and jump determinism:** seeks out of order and back to sampled checkpoints; requires PNG mean pixel diff `<= 2/255` (bit-exact `0/255` target for Scroll).
   - **Deterministic offline audio verification (Cinematic):** renders the WebAudio mix via `OfflineAudioContext` and reports peak level (flagging clipping), loudness, and measured level/duration of each planned silence.
   - **Interactive, narration, and fallback smoke checks:** verifies start-gate dismissal, keyboard controls (`ArrowRight`, `Space`, `ArrowLeft`, `O`, `M`, `A`, plus `C` subtitles and `N` presenter notes when enabled), any interactive widgets (such as a split divider), `prefers-reduced-motion: reduce`, `390x844` portrait rendering, and reports final bundle size (checking against an optional caller-supplied size target when provided, and emitting a non-blocking advisory note if a single-file bundle exceeds 8 MB for host attachment compatibility). When Cinematic narration is enabled, also verifies embedded narration clips decode cleanly, `C` toggles subtitles inside their reserved safe zone, and rapid stepping produces zero overlapping voice tracks.

2. **Visual capture suite (retained in `<project>/review/`).**
   `pregate` produces standardized visual artifacts so reviewers never rely on a single noisy metric:
   - **Desktop full-run contact sheets (`1280x720`, WITH typography visible):** evenly spaced frames scaled to piece length (covering every scene/chapter, including any closing hold or colophon).
   - **Dense transition strips:** 8-10 frames per seam (`0.2 s` step for Cinematic; fine progress step across every interstitial for Scroll) to expose pops, ghosting, near-plane clips, or choppy wipes.
   - **True-aspect mobile portrait sheet (`390x844`):** tiled strictly at native portrait aspect ratio (`260x562` tiles, NEVER stretched into 16:9 tiles) so aspect distortion is never fabricated.
   - **Text-hidden diagnostic sheet (`?notext=1`):** used strictly as a qualitative story-from-pictures diagnostic to catch decorative wallpaper beside text, never for numeric or pass/fail scoring.
   - **Interactive UI snapshots (Cinematic):** live start gate, scene overview modal (`O`) showing real thumbnails, and subtitle safe-zone / optional presenter-notes overlays when enabled.

3. **Independent director vision review (`setpiece review`).**
   - Uses a fresh, independent reviewer session (separate from the builder's session and prompt) via `Intelligence` (`AgentRequest.images`), optionally on a distinct `<provider>/<model>` (`review_model`).
   - Evaluates **literal rendering first** ("what is actually visible on screen"), then judges against the Production Study and craft bar: lighting and materials, typography scale/contrast/safe zones, negative space (zero muddy scrims), seam continuity, late-act craft retention, portrait framing (including preserved visual relationships, not merely a single visible anchor), subtitle clearance (when narration is enabled), and in factual/hybrid mode both caption fidelity and **visual assertion fidelity** (flagging visuals that imply unsupported causality or contradict `fact-sheet.md` even when text is accurate).
   - **Ranked defect list, not a numeric or pass/fail gate:** `review` outputs concrete per-frame defects ranked by impact (literal observation, flaw, concrete fix) without gating on a single unreliable 1-10 or pass/fail vision verdict.

4. **Passage-level baseline regression protection.**
   - Human-selected baselines are tracked at the **rendered passage level** (not merely whole-build hashes or raw plate hashes, since a new overlay or shader can degrade an approved passage even when the underlying plate is unchanged).
   - When revising an existing piece (`setpiece revise`), `review` compares each passage against **both** the immediately preceding build **and** that passage's last human-approved take (when recorded), supporting effect-off comparisons where removing an effect is a valid win.
   - An internal one-shot gate is never promoted to a human-preferred baseline.

5. **Configurable polish loop and explicit plateau detection.**
   - Default `realize` workflow runs: build -> `pregate` -> independent `review` -> **default 1 targeted director polish pass** (`revise`, skipped early if no actionable defects are found, or configurable by the caller via `max_revisions` / explicit `setpiece revise` calls) -> final `pregate` + `review`.
   - **Explicit plateau stop:** if a `revise` pass returns substantially the same defects on the same passages, Setpiece stops and reports the underlying structural or asset bottleneck honestly instead of spending further rounds.

6. **Honest verification boundaries (never overclaim).**
   - Automated and vision checks verify **rendered frames, transitions, determinism, controls, text/bounds, offline audio levels/silences, subtitle safe zones, narration decode/non-overlap, and offline execution**.
   - They do **not** establish subjective audio mix quality, voice cadence/feel (human ears), live trackpad scroll feel, or rendering inside a specific third-party host Canvas sandbox until observed there. Every completion report separates what was verified from what still awaits human playback/listening, and states clearly whether the study was human-approved or proved internally in one-shot mode.

## Check

- Inject a deliberate WebGL shader syntax error, black frame, or near-empty low-variance frame into a test scene: `setpiece pregate` fails non-zero before invoking any vision model and names the failing beat/shader.
- Inject a deliberate misquoted line or text-vs-text overlap into a factual test build: `setpiece pregate` catches it deterministically via `window.__textAt`.
- Inject a clipped WebAudio peak or shrunken silence into a Cinematic build: `setpiece pregate` reports the peak and silence measurement via offline render.
- Inject a deliberate portrait relationship crop or factual visual-causality mismatch: `setpiece review` reports the specific frame ID and concrete defect in its ranked defect list.
- Verify portrait contact sheets programmatically: tile aspect ratio matches `390 / 844` within `1%`.
- Verify narrated Cinematic playback checks: rapid `ArrowRight`/`ArrowLeft` stepping triggers zero overlapping voice tracks and `C` toggles subtitles cleanly.
- Verify a completed run report: explicitly lists automated results, ranked review findings/fixes, remaining weaknesses, study approval provenance (human vs. internal one-shot), and unverified live-playback/audio boundaries.

## Left Open

- Exact vision prompt wording and optional rubric calibration across model providers.
- Future optional MP4 preview muxing (`ffmpeg` combining captured frames + offline rendered audio) to make human playback review even easier.
