# Setpiece Vision (DRAFT)

Status: DRAFT (awaiting Marc's sign-off; not an approved contract or implementation commitment)

Setpiece is an Amplifier Smart Tool that produces self-contained, interactive visual web stories. Given a topic, source material, or an upstream storyboard, it directs and builds a finished HTML experience in the interaction form that best fits the audience: **Cinematic** (presenter-controlled interactive 3D/WebGL decks) or **Scroll** (reader-controlled scrollytelling essays).

Most web generators emit ordinary slide decks with decoration or newsroom sidebars beside generic animations. Setpiece packages the production craft that makes visual web stories hold together: an original visual world anchored by one protagonist object with physical verbs, deliberate transitions between scenes, negative-space typography without muddy scrims, real GPU-rendered verification, and an independent visual review pass before delivery.

## Core thesis: reusable engine, original art direction

Setpiece separates what is reusable from what must be invented fresh for every story:

- **Reusable (owned by Setpiece):** modular scene-deck and hybrid WebGL2 scroll runtimes, deterministic seek/capture hooks, automated GPU-Chromium pre-gates, independent multi-lens vision review, and portable single-file HTML packaging.
- **Original every time (locked in art direction before building):** opening hook, protagonist object and its verbs, lighting world and palette, visual style language (editorial photography, printmaking, architectural drafting, procedural shaders, or mathematical animation), transition vocabulary, and ending payoff. Setpiece never clones another piece's beat sequence or signature gags.

## Goals

Each goal names an outcome a person or calling agent can check:

1. **Match the interaction form to the story.** Produce a portable, zero-network single-file HTML deliverable in whichever form serves the audience: a **Cinematic** presenter deck (modular WebGL2/Three.js scenes, live controls, speaker notes, procedural WebAudio) or a **Scroll** scrollytelling essay (hybrid WebGL2, negative-space visual plates, shader interstitials, coordinate-locked SVG leaders, and a full reduced-motion reading edition).
2. **Reviewable Production Study before full build.** Before spending rounds building a full piece, produce a compact, inspectable Production Study (verified fact sheet, original art-direction brief, explicit Asset Manifest, seam storyboard, and a playable 2-beat vertical slice) so creative choices can be steered while changes are cheap.
3. **Open input and asset pipeline.** Accept a raw brief, source material, or any caller-supplied storyboard/outline regardless of how it was authored, and expose an explicit Asset Manifest so the calling agent, a human creator, or any external media tool (image generators, motion/video tools, 3D renderers, or sound/voice tools) can supply or lock any asset without Setpiece overwriting it.
4. **Honest, pixel-grounded verification.** Never declare a build finished from code checks or a builder's self-report. Every deliverable passes a free automated GPU-Chromium pre-gate and an independent multi-lens vision review (desktop with type, dense seam strips, true-aspect portrait, and regression against the last human-preferred cut), while honestly disclosing what still needs human eyes or ears (such as audio mix balance and live scroll feel).

## Non-Goals

What Setpiece deliberately leaves to other tools, hosts, or the caller:

- **General website or application building.** Setpiece makes focused, story-driven interactive web setpieces, not marketing sites, CMS templates, or CRUD apps.
- **Owning general-purpose narrative storyboarding.** Setpiece accepts any upstream storyboard or outline a caller brings, and owns only browser-specific production planning (the Production Study).
- **Requiring a server or custom viewer to experience outputs.** Both Production Studies and finished deliverables are self-contained HTML files that open directly in any browser or host preview surface. Optional convenience surfaces remain separate adapters over the library.
- **Replacing specialist media production suites.** Setpiece ships a self-sufficient baseline (WebGL2/Three.js, shader interstitials, procedural WebAudio, and optional pluggable image-plate generation), while letting callers bring richer motion clips, custom 3D rigs, or recorded audio through the open Asset Manifest.

## Principles

- **The library is the tool.** Every capability lives in `setpiece.lib`; the CLI and any optional surface are thin wrappers over it.
- **Deterministic paths need no credentials.** Inspection, asset validation, bundling, GPU capture, and automated pre-gates run locally without any model provider configured.
- **Intelligence behind an interface.** Agent turns run through `setpiece.intelligence` (`amplifier-agent` primary), and raster media generation stays behind an explicit, swappable boundary.
- **Truthful sourcing.** Claims on screen and in speaker notes come strictly from the verified fact sheet; caveats and attributions stay visible, and real people are never depicted as synthetic likenesses.

## Contracts (DRAFT)

- `contracts/invocation.v1.md`: library/CLI surface, deterministic vs. model-backed paths, provider and image-generation boundary, workspace layout, and failure semantics.
- `contracts/production-study.v1.md`: the Gate 0-2 reviewable checkpoint (fact sheet, original art direction, Asset Manifest, seam storyboard, and playable 2-beat vertical slice).
- `contracts/realization-and-forms.v1.md`: behavioral and craft promises for Cinematic and Scroll deliverables, accessibility, and portable HTML packaging.
- `contracts/verification-and-review.v1.md`: automated GPU-Chromium pre-gate, independent multi-lens vision review, polish loop, and verification boundaries.

## Open Decisions

1. **Image generation ownership (see `contracts/invocation.v1.md`):** Should raster image-plate generation support both caller-supplied assets and an optional built-in `ImageBackend` adapter (OpenAI / Gemini / custom callable) for standalone CLI runs, or stay strictly caller-supplied via the Asset Manifest?
2. **Additional agent provider extras:** Start with `amplifier-agent` + `--skill` (which already routes across multiple LLM providers), and decide later whether additional harness extras (`claude`, `codex`, `copilot`) are needed before any public catalog submission.
3. **Optional storyboard handoff schema:** Define a clean, tool-agnostic JSON/directory schema for callers who want to pass an upstream storyboard into `study` without coupling Setpiece to any specific authoring tool.
