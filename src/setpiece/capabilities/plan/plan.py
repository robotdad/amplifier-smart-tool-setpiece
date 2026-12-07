"""Gate 0-2 Production Study planner (`setpiece plan`)."""

import asyncio
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from setpiece.capabilities.assets.validate_assets import load_asset_manifest
from setpiece.capabilities.build.build import build
from setpiece.capabilities.intelligence_models.intelligence_models import reasoning_effort_for
from setpiece.capabilities.plan.brief_lint import validate_brief_or_raise
from setpiece.capabilities.pregate.pregate import pregate
from setpiece.capabilities.review.review import review
from setpiece.core.progress import emit_progress
from setpiece.intelligence.interface import Intelligence, select_intelligence, stall_guard_config
from setpiece.intelligence.schemas import AgentRequest, HostWorkspace
from setpiece.media.interface import ImageBackend, NarrationBackend, fulfill_asset_slots
from setpiece.schemas import (
    DEFAULT_INTELLIGENCE_MODELS,
    AgentProvider,
    ApprovalProvenance,
    AssetManifest,
    FormKind,
    GroundingMode,
    PlanReport,
    ReasoningEffort,
    SetpieceError,
    StoryboardHandoff,
)


class _PlanSummaryOutput(BaseModel):
    riskiest_beat: str = Field(description="ID/name of the riskiest or least-proven beat chosen for the vertical slice")
    slice_asset_ids: list[str] = Field(
        default_factory=list,
        description="Asset IDs from assets.json required specifically to build the playable vertical slice",
    )


def _format_input_context(brief: str, storyboard: StoryboardHandoff | None, sources: list[str]) -> str:
    blocks: list[str] = []
    if brief.strip():
        blocks.append(f"BRIEF:\n{brief.strip()}")
    if storyboard is not None:
        blocks.append(f"UPSTREAM STORYBOARD HANDOFF (tool-agnostic):\n{storyboard.model_dump_json(indent=2)}")
    if sources:
        blocks.append("SUPPLIED SOURCES:\n" + "\n---\n".join(sources))
    return "\n\n".join(blocks)


def _preserve_locked_assets(project_dir: Path, before_manifest: AssetManifest | None) -> AssetManifest:
    """Reload assets.json written by the planning agent and restore any pre-existing caller-locked entries."""
    _, _, current = load_asset_manifest(project_dir)
    if before_manifest is None:
        return current
    locked_by_id = {entry.id: entry for entry in before_manifest.assets if entry.locked}
    if not locked_by_id:
        return current
    merged = []
    seen: set[str] = set()
    for entry in current.assets:
        if entry.id in locked_by_id:
            merged.append(locked_by_id[entry.id])
            seen.add(entry.id)
        else:
            merged.append(entry)
            seen.add(entry.id)
    for asset_id, locked_entry in locked_by_id.items():
        if asset_id not in seen:
            merged.append(locked_entry)
    current.assets = merged
    (project_dir / "assets.json").write_text(current.model_dump_json(indent=2), encoding="utf-8")
    return current


async def plan(
    project_dir: Path,
    form: FormKind,
    brief: str = "",
    storyboard: StoryboardHandoff | None = None,
    sources: list[str] | None = None,
    grounding: GroundingMode = "factual",
    narration: bool = False,
    slice_beats: int = 2,
    study_approval: ApprovalProvenance = "unapproved",
    image_backend: ImageBackend | None = None,
    narration_backend: NarrationBackend | None = None,
    intelligence: Intelligence | None = None,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    review_model: str | None = None,
    reasoning_effort: ReasoningEffort | None = None,
) -> PlanReport:
    """Produce a Gate 0-2 Production Study (fact sheet, art direction, assets.json, seams.md, playable slice)."""
    if not brief.strip() and storyboard is None:
        raise SetpieceError(
            code="plan-input-missing",
            message="Either `brief` or `storyboard` must be provided to `setpiece plan`.",
            remedy="Pass a topic/brief string or a StoryboardHandoff payload.",
        )

    brief_warnings = validate_brief_or_raise(brief, has_storyboard=storyboard is not None)
    for warning in brief_warnings:
        emit_progress("plan", f"brief warning: {warning}")

    resolved_dir = project_dir.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)
    selected, resolved_model = select_intelligence(intelligence, agent_provider, model, DEFAULT_INTELLIGENCE_MODELS)
    effort = reasoning_effort_for(resolved_model, reasoning_effort)
    selected.preflight()

    existing_manifest: AssetManifest | None = None
    if (resolved_dir / "assets.json").is_file():
        _, _, existing_manifest = load_asset_manifest(resolved_dir)

    fact_path = resolved_dir / "fact-sheet.md"
    treatment_path = resolved_dir / "treatment.md"
    seams_path = resolved_dir / "seams.md"
    assets_path = resolved_dir / "assets.json"

    already_planned = (
        fact_path.is_file() and treatment_path.is_file() and seams_path.is_file() and assets_path.is_file()
    )
    riskiest_beat = ""
    slice_asset_ids: list[str] = []

    if not already_planned:
        context_block = _format_input_context(brief, storyboard, sources or [])
        grounding_rule = (
            "GROUNDING MODE: creative. Write `# Grounding\\n\\nmode: creative` into fact-sheet.md. "
            "Do NOT inject artificial disclaimers or 'illustration' labels."
            if grounding == "creative"
            else (
                f"GROUNDING MODE: {grounding}. Write verified dates, numbers, verbatim quotes, attributions, and caveats "
                "into fact-sheet.md. Facts supplied explicitly in the user brief count as caller-supplied record; "
                "if web search is unavailable or errors, do not retry repeatedly - ground strictly in the brief and supplied sources. "
                "Nothing factual may appear later unless it is in fact-sheet.md."
            )
        )
        form_rules = (
            "FORM: cinematic (modular WebGL2/Three.js scenes, motivated directional light, bold display typography, "
            "procedural WebAudio + silences"
            + (", PLUS optional narration + synchronized subtitles (`C` toggle)" if narration else "")
            + ")."
            if form == "cinematic"
            else (
                "FORM: scroll (3-layer hybrid WebGL2 + negative-space plates + code-driven shader interstitials + "
                "live DOM/SVG overlays + full prefers-reduced-motion reading edition; reading-led, NO narration). "
                "For every beat in assets.json, set `motion_mode` to `frame_sequence`, `live_3d`, or `plate_shader`."
            )
        )
        plan_prompt = f"""You are directing Gates 0-1 of a Setpiece Production Study in workspace {resolved_dir}.

{context_block}

{grounding_rule}
{form_rules}

Write these four files inside {resolved_dir}:
1. `fact-sheet.md` (following grounding mode above).
2. `treatment.md`:
   - Plain-text argument/emotional arc (one sentence per beat).
   - ONE protagonist object/world + its physical verbs (cut any beat requiring a coded symbol decoder key).
   - Original arbitrary visual style bible (opening hook, motivated directional lighting recipe, palette, typography hierarchy, scale ladder, ending payoff).
   - Originality test: unless deliberate homage was requested, verify removing any reference piece's signature gag still leaves the reveal motivated by THIS subject.
   - Explicitly identify the **riskiest / least-proven beat** to prove in the {slice_beats}-beat vertical slice (do NOT default to the easiest opening beat).
3. `seams.md`: for EVERY transition, specify outgoing anchor, **what is visible at 50% midpoint** (reject half-A/half-B crossfades), incoming reading composition, and transition primitive.
4. `assets.json`: valid JSON matching Setpiece's `AssetManifest` schema EXACTLY:
   - Top-level fields: `schema_version: 1`, `project` (string), `form: "{form}"`, `grounding: "{grounding}"`, `narration: {str(narration).lower()}`, `assets: [...]`.
   - Every item in `assets` MUST use ONLY these exact enum literals:
     * `id`: kebab-case string (e.g. `"plate-01-harbor"`, `"shader-02-refraction"`)
     * `kind`: ONE OF `"plate"`, `"frame_sequence"`, `"mesh_texture"`, `"data_module"`, `"audio_clip"`, `"narration_clip"` (use `"data_module"` or `"mesh_texture"` for code/WebGL shaders, NEVER `"shader"`)
     * `production_path`: ONE OF `"builtin-shader"`, `"builtin-math"`, `"generate-plate"`, `"generate-narration"`, `"caller-supplied"`, `"optional-gap"` (use `"builtin-shader"` for code shaders, `"builtin-math"` for internal JS/JSON data/content modules authored by the builder, `"generate-plate"` for generated image plates; use `"caller-supplied"` ONLY for external binary media files the user must supply, NEVER for internal `data_module` fixtures)
     * `motion_mode`: ONE OF `"frame_sequence"`, `"live_3d"`, `"plate_shader"`, or `null`
     * `status`: ONE OF `"planned"`, `"supplied"`, `"generated"`, `"verified"`, `"missing_optional"`
     * `role` (string), `beat_id` (string or null), `spec` (object with optional `aspect_ratio`, `palette_lighting`, `negative_space_zone`, `seam_handles`, `art_direction_rules`, `anchors`), `prompt` (string or null), `locked` (boolean, default `false`).
   - Do NOT invent extra enum strings; validate your JSON mentally against the exact literals above before calling the submit tool.

After writing all four files, call the submit tool with `riskiest_beat` and `slice_asset_ids` (the exact IDs from `assets.json` needed for the {slice_beats}-beat vertical slice)."""

        emit_progress("plan", f"Gate 0-1 study planning ({form}, {grounding}) with {resolved_model}")
        g1_calls, g1_idle = stall_guard_config(default_tool_calls=60, default_idle_seconds=900)
        req1 = AgentRequest(
            model=resolved_model,
            initial_message=plan_prompt,
            reasoning_effort=effort,
            workspace=HostWorkspace(path=resolved_dir),
            output_schema=_PlanSummaryOutput.model_json_schema(),
            timeout_seconds=None,
            stall_tool_calls=g1_calls,
            stall_idle_seconds=g1_idle,
        )
        run1 = await selected.start(req1)
        try:
            res1 = await run1.result()
        except asyncio.CancelledError:
            await run1.cancel()
            raise

        if res1.error or res1.output is None:
            raise SetpieceError(
                code="plan-gate1-failed",
                message=f"Production Study planning failed at Gate 0-1: {res1.error or 'no summary submitted'}",
                remedy="Check provider configuration and brief inputs, then re-run `setpiece plan`.",
            )
        summary = _PlanSummaryOutput.model_validate(res1.output)
        riskiest_beat = summary.riskiest_beat
        slice_asset_ids = summary.slice_asset_ids
        (resolved_dir / "plan-meta.json").write_text(summary.model_dump_json(indent=2), encoding="utf-8")
    elif (resolved_dir / "plan-meta.json").is_file():
        meta = _PlanSummaryOutput.model_validate(
            json.loads((resolved_dir / "plan-meta.json").read_text(encoding="utf-8"))
        )
        riskiest_beat = meta.riskiest_beat
        slice_asset_ids = meta.slice_asset_ids

    manifest = _preserve_locked_assets(resolved_dir, existing_manifest)

    # Fulfill only the slice slots; if any required slice slots lack a backend or fail generation, hand back cleanly!
    emit_progress("plan", "checking and fulfilling slice asset slots")
    target_slots = set(slice_asset_ids) if slice_asset_ids else None
    failure_notes: dict[str, str] = {}
    unfilled = await fulfill_asset_slots(
        resolved_dir,
        manifest,
        slot_ids=target_slots,
        image_backend=image_backend,
        narration_backend=narration_backend,
        fail_on_missing=False,
        failure_notes=failure_notes,
    )
    if unfilled:
        note_suffix = ""
        if failure_notes:
            note_suffix = " Adapter note: " + "; ".join(f"{k}: {v}" for k, v in failure_notes.items()) + "."
        emit_progress("plan", f"awaiting assets: {', '.join(unfilled)}")
        return PlanReport(
            status="awaiting_assets",
            project_dir=str(resolved_dir),
            form=form,
            grounding=grounding,
            study_approval=study_approval,
            fact_sheet_path=str(fact_path),
            treatment_path=str(treatment_path),
            assets_manifest_path=str(assets_path),
            seams_path=str(seams_path),
            study_html_path=None,
            awaiting_asset_ids=unfilled,
            riskiest_beat=riskiest_beat,
            brief_warnings=brief_warnings,
            next_step=(
                f"Populate and lock asset slot(s) {', '.join(unfilled)} in {assets_path} (or configure an "
                "ImageBackend/NarrationBackend), then re-run `setpiece plan` on this project directory to build study.html."
                f"{note_suffix}"
            ),
        )

    # Gate 2: Build playable vertical slice (riskiest beat + live seam) into src/ -> study.html
    scroll_rm_rule = (
        "\n- Reduced motion (`prefers-reduced-motion: reduce`): render a complete, scrollable stacked reading edition "
        "in normal document flow (NEVER collapse `.scroll-track` to a static `100vh` box), AND include a quiet "
        "`Preview motion` toggle button when reduced motion is active. Scope ALL reduced-motion overrides (including "
        '`transition: none` and `animation: none`) under `html:not([data-motion-override="preview"])` so clicking '
        "`Preview motion` restores smooth transitions and scrolling cleanly."
        if form == "scroll"
        else ""
    )
    slice_prompt = f"""You are building Gate 2 (Playable Vertical Slice) for the Setpiece Production Study in {resolved_dir}.
Read `treatment.md`, `seams.md`, `fact-sheet.md`, and `assets.json` in this workspace.
Build a clean, modular `src/` (`src/main.js`, `src/styles.css`, `src/template.html`) that implements:
- A real, playable {slice_beats}-beat vertical slice featuring the riskiest beat ({riskiest_beat}) plus its live seam/interstitial in the real target engine ({form}).
- Required deterministic hooks: `?capture=1`, `?notext=1`, `window.__ready = true`, `window.__textAt(x)` returning `[{{"text", "x", "y", "width", "height", "kind"}}]`, plus `window.__film = {{ duration, beatCount, seek(t), gotoBeat(i) }}` (for cinematic) or `window.__seek(u)` + `window.__settle()` (for scroll), and `window.__seams`.{scroll_rm_rule}
- For cinematic with narration={narration}: include a sample voice/subtitle cue (`C` toggles subtitles ON by default).
- Zero external runtime URLs (bundle everything locally; Three.js if needed is importable via esbuild; import local image/audio assets via ES `import url from '../assets/...'` so esbuild inlines them as `data:` URIs with zero `file://` CORS issues; do not include `<script src="./main.js">` in `src/template.html` and do not `import './styles.css'` from `src/main.js` because Setpiece inlines `src/styles.css` automatically).
- Do NOT overwrite any locked file in `assets.json`.
- Edit files directly inside `{resolved_dir}/src/` and stop cleanly as soon as `src/` is written. Do NOT copy `src/` to `/tmp` or build your own Playwright screenshot/pixel-inspection harness — Setpiece automatically runs `build`, GPU-Chromium `pregate`, and independent vision `review` immediately after you stop.

When `src/` is ready, stop cleanly so Setpiece can bundle `study.html`, run `pregate`, and run independent vision `review`."""

    emit_progress("plan", f"Gate 2 building playable vertical slice ({riskiest_beat}) with {resolved_model}")
    g2_calls, g2_idle = stall_guard_config(default_tool_calls=80, default_idle_seconds=1200)
    req2 = AgentRequest(
        model=resolved_model,
        initial_message=slice_prompt,
        reasoning_effort=effort,
        workspace=HostWorkspace(path=resolved_dir),
        timeout_seconds=None,
        stall_tool_calls=g2_calls,
        stall_idle_seconds=g2_idle,
        progress_subpath="src",
    )
    run2 = await selected.start(req2)
    try:
        res2 = await run2.result()
    except asyncio.CancelledError:
        await run2.cancel()
        raise

    if res2.error:
        raise SetpieceError(
            code="plan-slice-failed",
            message=f"Vertical slice build failed: {res2.error}",
            remedy="Inspect `src/` in the project directory and re-run `setpiece plan`.",
        )

    study_html = resolved_dir / "study.html"
    emit_progress("plan", f"bundling {study_html.name}")
    build_rep = build(resolved_dir, output_path=study_html, form=form)
    pre_rep = pregate(Path(build_rep.output_path), review_dir=resolved_dir / "review-study", form=form)
    rev_rep = await review(
        pre_rep,
        project_dir=resolved_dir,
        intelligence=intelligence,
        agent_provider=agent_provider,
        model=model,
        review_model=review_model,
        reasoning_effort=reasoning_effort,
    )

    critical_count = sum(1 for d in rev_rep.defects if d.severity == "critical")
    needs_rev = (not pre_rep.ok) or critical_count > 0
    status: Literal["ready", "needs_revision"] = "needs_revision" if needs_rev else "ready"
    if needs_rev:
        reasons: list[str] = []
        if not pre_rep.ok:
            reasons.append(f"pregate failed ({len(pre_rep.failures)} failure(s))")
        if critical_count > 0:
            reasons.append(f"independent vision review found {critical_count} critical defect(s)")
        next_step = (
            f"Study {build_rep.output_path} needs revision before realization ({'; '.join(reasons)}). "
            f"Inspect the contact sheets and run `setpiece revise {resolved_dir} {build_rep.output_path}`."
        )
    else:
        next_step = f"Review {build_rep.output_path} and adjust direction or assets.json if desired, then run `setpiece realize {resolved_dir}`."
    emit_progress("plan", f"complete ({status}, critical_defects={critical_count}, pregate_ok={pre_rep.ok})")

    return PlanReport(
        status=status,
        project_dir=str(resolved_dir),
        form=form,
        grounding=grounding,
        study_approval=study_approval,
        fact_sheet_path=str(fact_path),
        treatment_path=str(treatment_path),
        assets_manifest_path=str(assets_path),
        seams_path=str(seams_path),
        study_html_path=build_rep.output_path,
        awaiting_asset_ids=[],
        critical_defect_count=critical_count,
        riskiest_beat=riskiest_beat,
        brief_warnings=brief_warnings,
        pregate=pre_rep,
        review=rev_rep,
        next_step=next_step,
    )
