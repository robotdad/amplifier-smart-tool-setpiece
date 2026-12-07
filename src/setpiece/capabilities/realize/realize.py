"""Full Cinematic or Scroll realization (`setpiece realize`) with internal Gates 0-2 and configurable polish loop."""

import asyncio
from pathlib import Path

from setpiece.capabilities.assets.validate_assets import load_asset_manifest
from setpiece.capabilities.build.build import build
from setpiece.capabilities.intelligence_models.intelligence_models import reasoning_effort_for
from setpiece.capabilities.plan.plan import plan
from setpiece.capabilities.pregate.pregate import pregate
from setpiece.capabilities.review.review import review
from setpiece.capabilities.revise.revise import revise
from setpiece.core.progress import emit_progress
from setpiece.intelligence.interface import Intelligence, select_intelligence, stall_guard_config
from setpiece.intelligence.schemas import AgentRequest, HostWorkspace
from setpiece.media.interface import ImageBackend, NarrationBackend, fulfill_asset_slots
from setpiece.runtime.sheets import sha256_file
from setpiece.schemas import (
    DEFAULT_INTELLIGENCE_MODELS,
    AgentProvider,
    ApprovalProvenance,
    FormKind,
    GroundingMode,
    PassageBaseline,
    RealizeReport,
    ReasoningEffort,
    SetpieceError,
    StoryboardHandoff,
    resolve_project_path,
)


def _snapshot_locked(project_dir: Path) -> dict[str, tuple[Path, str]]:
    _, _, manifest = load_asset_manifest(project_dir)
    locked: dict[str, tuple[Path, str]] = {}
    for entry in manifest.assets:
        if entry.locked and entry.path is not None:
            resolved = resolve_project_path(project_dir, entry.path)
            if resolved.is_file():
                locked[entry.id] = (resolved, sha256_file(resolved))
    return locked


def _assert_locked_intact(locked: dict[str, tuple[Path, str]]) -> None:
    for asset_id, (path, digest) in locked.items():
        if not path.is_file() or sha256_file(path) != digest:
            raise SetpieceError(
                code="locked-asset-modified",
                message=f"Locked asset {asset_id!r} at {path} was modified during realization.",
                remedy="Restore the locked asset bytes; Setpiece never overwrites caller-locked assets.",
            )


async def realize(
    project_dir: Path,
    form: FormKind | None = None,
    brief: str = "",
    storyboard: StoryboardHandoff | None = None,
    sources: list[str] | None = None,
    grounding: GroundingMode = "factual",
    narration: bool = False,
    output_path: Path | None = None,
    target_bytes: int | None = None,
    max_revisions: int = 1,
    human_approved_study: bool = False,
    baselines: list[PassageBaseline] | None = None,
    image_backend: ImageBackend | None = None,
    narration_backend: NarrationBackend | None = None,
    intelligence: Intelligence | None = None,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    review_model: str | None = None,
    reasoning_effort: ReasoningEffort | None = None,
) -> RealizeReport:
    """Realize a complete Cinematic or Scroll HTML artifact from a Production Study or direct brief."""
    resolved_dir = project_dir.resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)

    has_study = (
        (resolved_dir / "treatment.md").is_file()
        and (resolved_dir / "assets.json").is_file()
        and (resolved_dir / "seams.md").is_file()
    )

    if not has_study:
        if form is None:
            raise SetpieceError(
                code="form-required",
                message="Direct one-shot `setpiece realize` requires `--form cinematic` or `--form scroll`.",
                remedy="Pass `--form cinematic` or `--form scroll`, or run `setpiece plan` first.",
            )
        study_provenance: ApprovalProvenance = "internal_one_shot"
        plan_rep = await plan(
            project_dir=resolved_dir,
            form=form,
            brief=brief,
            storyboard=storyboard,
            sources=sources,
            grounding=grounding,
            narration=narration,
            study_approval="internal_one_shot",
            image_backend=image_backend,
            narration_backend=narration_backend,
            intelligence=intelligence,
            agent_provider=agent_provider,
            model=model,
            review_model=review_model,
            reasoning_effort=reasoning_effort,
        )
        if plan_rep.status == "awaiting_assets":
            raise SetpieceError(
                code="missing-required-assets",
                message=f"Direct realization needs missing assets: {', '.join(plan_rep.awaiting_asset_ids)}.",
                remedy=plan_rep.next_step,
            )
        resolved_form = plan_rep.form
        resolved_grounding = plan_rep.grounding
    else:
        _, _, existing_manifest = load_asset_manifest(resolved_dir)
        resolved_form = form or existing_manifest.form
        resolved_grounding = existing_manifest.grounding
        narration = narration or existing_manifest.narration
        study_provenance = "human_approved" if human_approved_study else "unapproved"

    _, _, manifest = load_asset_manifest(resolved_dir)
    # Fulfill ALL required non-locked asset slots, failing loudly with both remedies if any required slot is unfilled.
    await fulfill_asset_slots(
        resolved_dir,
        manifest,
        slot_ids=None,
        image_backend=image_backend,
        narration_backend=narration_backend,
        fail_on_missing=True,
    )
    locked_before = _snapshot_locked(resolved_dir)

    selected, resolved_model = select_intelligence(intelligence, agent_provider, model, DEFAULT_INTELLIGENCE_MODELS)
    effort = reasoning_effort_for(resolved_model, reasoning_effort)
    selected.preflight()

    out_html = (output_path or (resolved_dir / f"{resolved_dir.name}.html")).resolve()
    narration_note = (
        "Cinematic narration ENABLED: embed voice clips from assets.json, duck ambience under speech, "
        "default subtitles ON (`C` toggles), pace autoplay to clip completion, and cut audio cleanly on manual stepping."
        if resolved_form == "cinematic" and narration
        else ""
    )

    realize_prompt = f"""You are realizing the FULL Setpiece ({resolved_form}) deliverable in {resolved_dir}.
Read `fact-sheet.md`, `treatment.md`, `seams.md`, and `assets.json` in this workspace completely.
Build clean modular `src/` (`src/main.js`, `src/styles.css`, `src/template.html`, plus per-scene/shader modules) satisfying ALL approved contracts:
- Faithful to the original art direction, protagonist object + verbs, and `Exit -> 50% Midpoint -> Entry` seams.
- Do NOT overwrite any locked file in `assets.json`.
- Zero external runtime URLs (inline everything locally). Import local assets via ES imports (`import plateUrl from '../assets/plates/...'`) so esbuild embeds them as `data:` URIs (never load raw relative `assets/...` URLs into WebGL `texImage2D`, which throws a `file://` CORS `SecurityError`). Do not add `<script src="./main.js">` to `src/template.html` and do not `import './styles.css'` from `src/main.js` (Setpiece's bundler injects `src/styles.css` and bundled `src/main.js` automatically).
- Expose deterministic capture hooks: `?capture=1`, `?notext=1`, `window.__ready = true`, `window.__textAt(x)`, `window.__seams`, plus `window.__film = {{ duration, beatCount, seek(t), gotoBeat(i), proj?(id) }}` + `window.__audioProbe` (for cinematic) OR `window.__seek(u)` + `window.__settle()` (for scroll).
- Form-specific polish:
  * Cinematic: viewer-controlled interactive 3D film (for direct end-user viewing, never a talk/presenter deck) built as modular `createStage` scenes with tight frustums, motivated directional lighting, `customProgramCacheKey`, live 1-frame WebGL thumbnails in `O` overview, procedural WebAudio + silences. {narration_note}
  * Scroll: 3-layer hybrid WebGL2 + negative-space plates (zero dark scrim cards) + tailored shader interstitials + exact JS/GLSL coordinate lock (`plateToViewport` mirroring `coverUv`) + mobile portrait focal-point reframing preserving key visual relationships + complete scrollable stacked `prefers-reduced-motion: reduce` reading edition (NEVER collapse `.scroll-track` to a static `100vh` box) with a quiet `Preview motion` toggle button (scope ALL reduced-motion CSS overrides including `transition: none`/`animation: none` under `html:not([data-motion-override="preview"])` so clicking `Preview motion` restores live transitions cleanly).

- Edit files directly inside `{resolved_dir}/src/` and stop cleanly as soon as `src/` is written. Do NOT copy `src/` to `/tmp` or build your own Playwright screenshot/pixel-inspection harness — Setpiece automatically runs `build`, GPU-Chromium `pregate`, and independent vision `review` immediately after you stop.

Stop cleanly once `src/` is ready so Setpiece can bundle, run `pregate`, run independent vision `review`, and execute the polish loop."""

    emit_progress("realize", f"building full {resolved_form} deliverable with {resolved_model}")
    r_calls, r_idle = stall_guard_config(default_tool_calls=80, default_idle_seconds=1200)
    req = AgentRequest(
        model=resolved_model,
        initial_message=realize_prompt,
        reasoning_effort=effort,
        workspace=HostWorkspace(path=resolved_dir),
        timeout_seconds=None,
        stall_tool_calls=r_calls,
        stall_idle_seconds=r_idle,
        progress_subpath="src",
    )
    run = await selected.start(req)
    try:
        res = await run.result()
    except asyncio.CancelledError:
        await run.cancel()
        raise

    if res.error:
        raise SetpieceError(
            code="realize-build-failed",
            message=f"Realization agent run failed: {res.error}",
            remedy="Inspect `src/` in the project directory and retry `setpiece realize`.",
        )

    _assert_locked_intact(locked_before)

    emit_progress("realize", f"bundling {out_html.name}")
    build_rep = build(resolved_dir, output_path=out_html, form=resolved_form, target_bytes=target_bytes)
    pre_rep = pregate(
        Path(build_rep.output_path),
        review_dir=resolved_dir / "review",
        form=resolved_form,
        target_bytes=target_bytes,
    )
    active_baselines = baselines if study_provenance == "human_approved" else []
    rev_rep = await review(
        pre_rep,
        project_dir=resolved_dir,
        baselines=active_baselines,
        intelligence=intelligence,
        agent_provider=agent_provider,
        model=model,
        review_model=review_model,
        reasoning_effort=reasoning_effort,
    )

    revisions_run = 0
    stopped_on_plateau = False
    plateau_reason: str | None = None

    while revisions_run < max(0, max_revisions) and rev_rep.defects:
        emit_progress("realize", f"starting revision pass {revisions_run + 1}/{max_revisions}")
        revise_rep = await revise(
            project_dir=resolved_dir,
            deliverable_path=Path(build_rep.output_path),
            previous_review=rev_rep,
            form=resolved_form,
            baselines=active_baselines,
            target_bytes=target_bytes,
            intelligence=intelligence,
            agent_provider=agent_provider,
            model=model,
            review_model=review_model,
            reasoning_effort=reasoning_effort,
        )
        revisions_run += 1
        pre_rep = revise_rep.pregate
        rev_rep = revise_rep.review
        build_rep = build(resolved_dir, output_path=out_html, form=resolved_form, target_bytes=target_bytes)
        if revise_rep.plateau_detected:
            stopped_on_plateau = True
            plateau_reason = revise_rep.plateau_reason
            break

    unverified = list(rev_rep.unverified_boundaries)
    if study_provenance == "internal_one_shot":
        unverified.append("Caller requested direct realization; study proved internally; no human preference recorded.")

    return RealizeReport(
        project_dir=str(resolved_dir),
        deliverable_path=build_rep.output_path,
        bytes=build_rep.bytes,
        sha256=build_rep.sha256,
        form=resolved_form,
        grounding=resolved_grounding,
        study_approval=study_provenance,
        revisions_run=revisions_run,
        stopped_on_plateau=stopped_on_plateau,
        plateau_reason=plateau_reason,
        build=build_rep,
        pregate=pre_rep,
        review=rev_rep,
        remaining_weaknesses=[f"[{d.severity}] {d.passage}: {d.flaw}" for d in rev_rep.defects],
        unverified_boundaries=unverified,
    )
