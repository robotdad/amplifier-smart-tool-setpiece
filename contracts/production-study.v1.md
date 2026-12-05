# Production Study Contract - v1

Status: DRAFT AMENDMENT (pending sign-off; approved baseline: f4709ee)
Relies on: `docs/00-vision.md` and `contracts/invocation.v1.md`.

**Who relies on this:** People steering creative direction, calling agents deciding whether to supply external media, and downstream realization builders.

**The promise:** Before spending tokens or time building a full interactive piece, Setpiece produces a compact, self-contained Production Study that establishes grounding (when factual), proves an original visual world, makes every asset and transition explicit, and lets a human inspect a real playable vertical slice.

## Commitments

1. **Gate 0: Grounding and Fact Sheet (`fact-sheet.md`).**
   - Declare the piece's grounding mode upfront: **factual** (reporting, science, history, technical explainers), **hybrid** (creative framing alongside real claims), or **creative** (fictional, artistic, conceptual, or brand work where factual sourcing is irrelevant).
   - For **factual** claims (in factual or hybrid pieces): every date, number, quote, attribution, and caveat (such as disputed priority or pending review) is verified and recorded with its source in `fact-sheet.md` before writing screen copy or narration scripts; nothing factual appears on screen, in narration/subtitles, or in optional presenter notes that is absent from `fact-sheet.md`.
   - For **creative** pieces (where facts are irrelevant): Gate 0 records `mode: creative` and imposes no artificial disclaimers or "illustration" labels that would break immersion.

2. **Gate 1: Original Art Direction and Metaphor Brief (`treatment.md`).**
   Every Production Study specifies five concrete items before asset creation or coding:
   - **Plain-text argument or emotional arc:** one sentence per beat. If the progression fails as plain text, motion cannot rescue it.
   - **Protagonist object and verbs:** one central physical object or world with enough verbs to enact every beat (for example: etch, reflect, cross, audit, obscure). **Cut rule:** any beat that requires a coded symbol puzzle (needing a decoder key) or an unrelated captioned prop is rewritten or cut here.
   - **Originality and arbitrary style direction:** explicit opening hook, lighting recipe (motivated directional key light, time of day, contrast floor; no murky emissive voids), **project-specific visual style bible** (directing whatever visual style fits the story or caller's intent rather than picking from a closed preset list), scale ladder, typography hierarchy, optional narration/subtitle plan (Cinematic only), and ending payoff. **Originality test:** unless the caller explicitly requests a deliberate homage, verify that removing any reference piece's signature visual gag still leaves the reveal motivated by *this* subject.
   - **Element and Asset Sheet (`assets.json`):** every recurring object, plate, frame sequence, 3D prop/material, computed dataset, and audio/narration stem assigned to a real production path (`builtin-shader`, `builtin-math`, `generate-plate`, `generate-narration`, `caller-supplied`, or `optional-gap`). For Scroll pieces, explicitly declare per beat whether the beat's action relies on a `frame_sequence`, a live 3D object, or a plate + shader interstitial so motion requirements are visible before building.
   - **Seam and Interstitial Storyboard (`seams.md`):** every transition specifies the outgoing anchor, **what is visible at 50% midpoint**, the incoming reading composition, and the transition primitive. **Crossfade rejection rule:** if the 50% midpoint is merely "half of image A blended over half of image B," redesign it or choose an intentional clean cut.

3. **Open, caller-editable Asset Manifest (`assets.json`).**
   Each entry in `assets.json` carries:

   ```text
   id              Stable slot identifier (e.g. "plate-01-oath", "seq-02-unfold", "audio-01-clip")
   kind            plate | frame_sequence | mesh_texture | data_module | audio_clip | narration_clip
   role            Exact narrative beat and visual job
   spec            Dimensions, aspect ratio, palette/lighting notes, required negative-space zone,
                   seam handles (for sequences), and any project-specific art-direction rules
   prompt          Ready-to-use generation/edit prompt or narration text (for generated slots)
   status          planned | supplied | generated | verified | missing_optional
   locked          boolean (true prevents Setpiece from overwriting or regenerating the slot)
   path            Relative path to asset file once present
   sha256          Verified hash of the accepted asset
   anchors         Optional vision-extracted normalized [x, y] landmark coordinates for SVG leaders
   ```

   - Any calling agent, human creator, or external media tool (image generators, motion/video tools, 3D renderers, or sound/voice tools) may populate any slot, set `locked: true`, and run `setpiece validate-assets` before `plan` resume or `realize`.
   - Every generated or supplied plate is inspected visually before entering the vertical slice; plates that break the visual bible, contain garbled text, or clutter required negative-space text zones are rejected and flagged for replacement.

4. **Gate 2: Playable Vertical Slice (`study.html`) and caller asset handoff.**
   - A Production Study is not just Markdown prose. It packages a **reviewable standalone HTML bundle (`study.html`)** containing:
     1. A concise summary of the visual bible, protagonist verbs, Asset Manifest status (including any explicit gaps), and seam storyboard.
     2. A **real, playable vertical slice** defaulting to **2 adjacent beats that include the treatment's riskiest or least-proven beat plus its live seam/interstitial** (not just the easiest opening beats; configurable when a caller requests more beats), built with the real target engine, real lighting/shaders, real typography, real controls/reversibility, initial sound cue (for Cinematic), and a **sample narration/subtitle cue** whenever Cinematic narration is requested.
   - **Caller-supplied asset handoff (`awaiting_assets`):** When a Scroll plan needs vertical-slice plates (or a Cinematic plan requests narration) and no matching backend adapter is configured, `plan` stops cleanly after writing `fact-sheet.md`, `treatment.md`, `seams.md`, and `assets.json` with exact prompts/specs, returning `awaiting_assets` naming the required slots. Once the caller populates and locks those slots and re-runs `plan`, Setpiece completes `study.html`.
   - The vertical slice passes automated pre-gate checks and side-by-side vision review before `plan` reports ready.

5. **Explicit approval boundary and provenance before full realization.**
   - `plan` stops cleanly after delivering the Production Study and names the concrete next step (`setpiece realize` once the human/caller approves or adjusts direction and fills any desired external asset slots).
   - Completion records distinguish **human-approved study/takes** from **internally proved one-shot studies** (`realize` from a direct brief records `study_approval: internal_one_shot`, never promoting an internal gate to a human-preferred baseline).
   - Choosing a simpler passage, removing an effect, or dropping a weak beat during the Production Study is recorded as a successful production decision, not a failure.

## Check

- Hand a completed Production Study (`study.html`, `treatment.md`, `assets.json`, `seams.md`) to a fresh reviewer who has never seen the chat history:
  - Can they state the protagonist object, its verbs, and the visual world without guessing?
  - Does every seam name a concrete 50% midpoint transformation rather than a vague phrase?
  - Does the embedded vertical slice run offline in Chromium with zero errors, real lighting/typography, reversible/playback controls, and a sample narration/subtitle cue when narration was requested?
  - For a purely creative brief (`mode: creative`), are zero artificial "illustration" or non-factual disclaimers injected?
  - If a caller replaces one asset in `assets.json` with `locked: true`, does `realize` preserve those exact bytes (matching SHA-256) without regenerating them?

## Left Open

- Internal prompt templates used to draft treatments and seam storyboards.
- Exact visual layout of the `study.html` wrapper page, provided the playable vertical slice renders at full fidelity without distorting viewport framing.
