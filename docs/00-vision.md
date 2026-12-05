# Setpiece Vision (DRAFT)

Status: DRAFT (awaiting Marc's sign-off; not an approved contract or implementation commitment)

Setpiece is an Amplifier Smart Tool that produces self-contained, interactive web stories in two forms: **Cinematic** (presenter-controlled 3D/WebGL decks, in the spirit of *The Last Boring Slide*) and **Scroll** (reader-controlled scrollytelling / scroll-driven visual essays).

Most web generators emit slide decks with decoration or newsroom sidebars beside generic animations. Setpiece packages the production craft that makes visual web stories actually work: an original visual world anchored by one protagonist object with physical verbs, deliberate seams between scenes, negative-space typography without muddy scrims, real GPU-rendered verification, and an independent visual review pass before delivery.

## Core thesis: reusable engine, original art direction

Setpiece separates what is reusable from what must be invented fresh for every story:

- **Reusable (owned by Setpiece):** modular scene-deck and hybrid WebGL2 scroll runtimes, deterministic seek/capture hooks, automated GPU-Chromium pre-gates, independent multi-lens vision review, and portable single-file HTML packaging.
- **Original every time (locked in art direction before building):** opening hook, protagonist object and its verbs, lighting world and palette, visual style language (drawing techniques from `lemo-opuscar`, editorial photography, printmaking, architectural drafting, or Manim-style geometry), transition vocabulary, and ending payoff. Setpiece never clones a reference's beat sequence or signature gags.

## Goals

Each goal names an outcome a person or calling agent can check:

1. **Two distinct, high-craft interactive web forms.** Produce both **Cinematic** presenter decks (modular WebGL2/Three.js scenes, live controls, speaker notes, procedural WebAudio) and **Scroll** scrollytelling essays (hybrid WebGL2 + negative-space plates + shader interstitials + coordinate-locked SVG leaders + full reduced-motion reading edition) as portable, zero-network single-file HTML artifacts.
2. **Reviewable Production Study before full build.** Before spending rounds building a full piece, produce a compact, inspectable Production Study (verified fact sheet, original art-direction brief, explicit Asset Manifest, seam storyboard, and a playable 2-beat vertical slice) so creative choices can be steered while changes are cheap.
3. **Open asset pipeline for callers and sibling tools.** Accept either a raw brief/topic or an optional upstream storyboard handoff (for example from *Stories*), and expose an explicit Asset Manifest so the calling agent or external tools (*Unfold*, *Foley*, *Audio*, *Infographic*, Veo, Blender, or real recordings) can supply or lock any plate, motion sequence, 3D asset, or audio clip without Setpiece overwriting it.
4. **Honest, pixel-grounded verification.** Never declare a build finished from code checks or a builder's self-report. Every deliverable passes a free automated GPU-Chromium pre-gate and an independent multi-lens vision review (desktop with type, dense seam strips, true-aspect portrait, and regression against the last human-preferred cut), while honestly disclosing what still needs human eyes or ears (such as audio mix balance and live scroll feel).

## Non-Goals

What Setpiece deliberately leaves to other tools, hosts, or the caller:

- **General website or app building.** Setpiece makes focused, story-driven interactive web setpieces, not marketing sites, CMS templates, or CRUD apps.
- **Owning narrative storyboarding across all media.** General narrative storyboarding remains with *Stories*; Setpiece consumes an optional storyboard handoff when supplied, and owns only browser-specific production planning (the Production Study).
- **Mandatory interactive server or MCP App in v1.** Because Setpiece's Production Studies and final pieces are standalone HTML files, the host (such as Amplifier Unified's Canvas or a browser) renders them directly. An optional `--mcp-app` dashboard is deferred to a later phase once the library and CLI prove out.
- **Promising full 3D modeling, video generation, or audio mastering inside v1.** Setpiece provides a self-sufficient baseline (WebGL2/Three.js, shader interstitials, procedural WebAudio, and optional pluggable image-plate generation), while routing richer motion clips, custom 3D rigs, or recorded audio cleanly through the open Asset Manifest.

## Principles

- **The library is the tool.** Every capability lives in `setpiece.lib`; the CLI and any future surface are thin wrappers over it.
- **Deterministic paths need no credentials.** Inspection, asset validation, bundling, GPU capture, and automated pre-gates run locally without any model provider configured.
- **Intelligence behind an interface.** Agent turns run through `setpiece.intelligence` (`amplifier-agent` first-class in v1), and media generation stays behind an explicit boundary (open question below).
- **Truthful sourcing.** Claims on screen and in speaker notes come strictly from the verified fact sheet; caveats and attributions stay visible, and real people are never depicted as synthetic likenesses.

## Contracts (DRAFT)

- `contracts/invocation.v1.md`: library/CLI surface, deterministic vs. model-backed paths, provider and image-generation boundary, workspace layout, and failure semantics.
- `contracts/production-study.v1.md`: the Gate 0-2 reviewable checkpoint (fact sheet, original art direction, Asset Manifest, seam storyboard, and playable 2-beat vertical slice).
- `contracts/realization-and-forms.v1.md`: behavioral and craft promises for Cinematic and Scroll deliverables, accessibility, and portable HTML packaging.
- `contracts/verification-and-review.v1.md`: automated GPU-Chromium pre-gate, independent multi-lens vision review, polish loop, and verification boundaries.

## Open Decisions

1. **Image generation ownership (see `contracts/invocation.v1.md`):** Should raster image-plate generation live behind an optional pluggable `ImageBackend` inside Setpiece (OpenAI / Gemini / custom callable), be delegated strictly back to the calling agent via the Asset Manifest, or support both (caller-supplied first, optional built-in `ImageBackend` when running standalone)?
2. **Additional agent provider extras:** v1 targets `amplifier-agent` + `--skill` (which already routes across multiple LLM providers). Confirm whether `claude`, `codex`, or `copilot` extras are needed before any public catalog submission.
3. **Stories storyboard handoff schema:** Define the minimal optional JSON/directory handoff contract once Setpiece's Production Study input stabilizes.
