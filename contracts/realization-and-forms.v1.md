# Realization and Forms Contract - v1

Status: DRAFT AMENDMENT (pending sign-off; approved baseline: f4709ee)
Relies on: `docs/00-vision.md`, `contracts/production-study.v1.md`, and `contracts/verification-and-review.v1.md`.

**Who relies on this:** Viewers experiencing finished Setpiece outputs in a browser or host Canvas, calling agents embedding or sharing deliverables, and builders implementing the two runtimes.

**The promise:** Every realized piece faithfully executes its chosen form (Cinematic or Scroll) as a fast, deterministic, offline-capable single-file HTML artifact with restrained chrome, readable typography, responsive mobile framing, and zero runtime network dependencies.

## Commitments

### Shared across forms

1. **Portable single-file HTML delivery.**
   - `setpiece build` produces one self-contained HTML file (bundled from modular `src/` via esbuild) that runs with **zero external network requests** at runtime (fonts, scripts, shaders, media plates, audio clips, and data modules embedded).
   - Bundle size follows the content rather than arbitrary hardcoded caps. Setpiece uses sensible compression (such as WebP plates and compressed audio) to stay lean, reports the final file size honestly, and honors an optional caller-supplied size target when targeting a specific host viewer limit.
   - When a project makes factual claims (`fact-sheet.md` present in factual or hybrid mode), quoted text, dates, attributions, and caveats match it verbatim. Purely creative pieces impose no fact-sheet constraints or disclaimers.

2. **Deterministic pure-function rendering and capture hooks.**
   Every deliverable renders deterministically from a single timeline/progress coordinate (seeded noise, zero hidden frame-to-frame drift) and exposes:

   ```text
   ?capture=1           Skips start gate, audio playback, and idle auto-advance
   ?notext=1            Hides non-diegetic overlay text for visual-story diagnostic checks only
   window.__ready       Boolean set true once fonts, textures, and WebGL shaders are compiled
   window.__textAt(x)   Returns active on-screen text strings and viewport bounding boxes at time t or progress u
   Cinematic API        window.__film = { duration, beatCount, seek(t), gotoBeat(i), proj?(id) }
   Scroll API           window.__seek(u)  (u in 0..1), window.__settle()
   ```

3. **Zero unrequested persistent chrome.**
   No top navigation bars, no floating "Read text / Sources" buttons, no persistent marketing headers. When citations or attribution are present, they live in a calm normal-flow editorial colophon at the end of the document (Scroll) or in a quiet end-card/optional notes drawer when requested (Cinematic).

### Form A: Cinematic (presenter- or playback-controlled interactive 3D/WebGL deck)

4. **Modular scene-deck runtime (`createDeck`).**
   - Built as self-contained, tightly bounded WebGL2/Three.js scenes joined by explicit physical or atmospheric transition primitives, rather than one giant monolithic world. Scene count, beat count, and total runtime are dictated by the story and content.
   - Each scene owns its own tight camera near/far frustum, motivated directional lighting, atmospheric depth, and unique Three.js shader cache keys (`customProgramCacheKey`) to prevent depth z-fighting and shader collisions.
   - Computed domains (mathematics, data, physics) use real precomputed or live-evaluated values, never decorative fake charts.

5. **Playback, stepping controls, and overview.**
   - Controls: `ArrowRight` / `Space` / Click advance, `ArrowLeft` back, `A` autoplay toggle (manual input immediately yields autoplay), `O` visual scene overview grid rendered from **real live 1-frame WebGL thumbnails**, `M` mute/unmute, `C` subtitles toggle (when narration is included), `F` fullscreen, `?` keyboard help. Optional `N` presenter notes drawer is included only when a piece is explicitly built for live human presenting.
   - Clean, minimal start gate (required for WebAudio/narration unlock in browsers; automatically bypassed under `?capture=1`).

6. **Typography, sound, and optional narration/subtitles.**
   - One crisp display hierarchy placed in reserved negative space (`>= 18 px` desktop sub-lines, `>= 15 px` portrait; max one short headline per beat) plus diegetic text rendered onto 3D surfaces where it inherits scene light.
   - Tight procedural WebAudio palette (ambience bed, filtered-noise and modal-resonator foley through convolution reverb and compressor, optional domain-driven harmonics, and deliberate silences before major turns) OR caller-supplied sound stems from `assets.json`. Never bare oscillator beeps.
   - **Optional narration and synchronized subtitles (Cinematic only):** Callers can opt into generated narration (via pluggable `NarrationBackend`) or supply recorded narration/excerpts via `assets.json`. When enabled:
     - Voice clips embed cleanly for offline playback and duck the ambience/foley bed underneath speech.
     - **Subtitles default ON** (`C` toggles) in a reserved lower safe zone that never collides with display headlines.
     - **Autoplay paces each beat to its narration clip's completion** (plus a brief settling hold), and **manual `ArrowRight`/`ArrowLeft` immediately jumps both scene and voice** cleanly without overlapping audio.

### Form B: Scroll (reader-controlled scrollytelling essay)

7. **3-layer hybrid WebGL2 + DOM/SVG runtime.**
   - **Layer 1 (Hero plates / media):** Unified-bible plates (sized/compressed sensibly, e.g. WebP) in whatever count the story needs, with quiet negative space composed upstream so typography **never** falls back on muddy dark scrim boxes. Supports caller-supplied or generated scrubbable WebP frame sequences (extracted via `ffmpeg` with seam handles), master-plate + phase-correlated differenced edit layers, nested re-photographed crops, and dual-input diagram restyles when a passage needs in-plate change.
   - **Layer 2 (Continuous GPU motion and shader interstitials):** Code-driven WebGL2 shader interstitials tailored to the visual world (for example: vertical chromatic pixel-smear with peak-gated horizontal blur, diagonal wedge + crisp AM halftone portal revealing the incoming plate, cosine-eased louvers without backface mirroring, or luminance-front-loaded binary halftone dissolves) plus optional live 3D WebGL hero object interludes. Never generic crossfades or one repeated wipe across the whole piece.
   - **Layer 3 (Live DOM/SVG interface toolkit):** Live DOM typography with adaptive ink polarity, exact JS-to-GLSL coordinate lock (`plateToViewport()` mirroring `coverUv()`) whenever anchored overlays are used, and optional editorial toolkit elements chosen to fit the piece's art direction (such as animated SVG hairline leader lines locked to landmark coordinates, subtle grid hairlines, a minimal wordmark, single-track chapter markers, and a calm normal-flow colophon when citations are present) rather than forcing one fixed editorial chrome onto every Scroll piece.

8. **Reversibility, mobile art direction, and reduced motion.**
   - Forward, backward, and jump scrolling produce bit-identical frames at any coordinate (`window.__seek(u)`). Keyboard scrolling (`Arrow`, `Page`, `Space`, `Home`, `End`) works alongside wheel and touch.
   - Mobile portrait (`390x844`) uses per-plate focal-point reframing (`focalX`, `focalY`, `zoom`, `panY`), optional soft top/bottom light veils, and piecewise pacing so subjects and **key visual relationships** (such as source, destination, and connecting trace, or subject and referent) remain intelligible rather than cropping half the relationship off-screen; supply an alternate portrait composition where a simple crop breaks the relationship.
   - `prefers-reduced-motion: reduce` switches cleanly to a complete stacked reading edition carrying the full narrative and imagery in normal document flow.

## Check

- Open a finished Cinematic or Scroll HTML file offline (`file://` or zero-network browser context): zero external requests, zero console/WebGL errors, all controls/scrolling responsive.
- Seek forward, jump to the end, and seek back to the midpoint: PNG frames match within `<= 2/255` (bit-identical for Scroll).
- On a narrated Cinematic piece: verify subtitles default ON, `C` toggles them, autoplay waits for narration completion, and rapid `ArrowRight`/`ArrowLeft` stepping produces zero overlapping audio tracks.
- Toggle `prefers-reduced-motion: reduce` on a Scroll deliverable: sticky scroll runway hides and the complete readable edition displays cleanly.
- Open in a `390x844` mobile viewport: hero subjects remain visible and headlines/body copy stay legible without edge clipping.

## Left Open

- Choice of WebGL2 helper library (raw WebGL2 vs. Three.js r170+) per form.
- Specific shader algorithms and visual motifs chosen in Gate 1 art direction.
- Optional future support for network-streamed progressive stride loaders (`32, 16, 8, 4, 2, 1`) when a caller explicitly targets hosted multi-file deployment rather than a single-file bundle.
