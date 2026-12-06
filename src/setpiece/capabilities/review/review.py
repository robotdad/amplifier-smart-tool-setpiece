"""Independent multi-lens director vision review (`setpiece review`)."""

import asyncio
import os
from pathlib import Path

from setpiece.capabilities.intelligence_models.intelligence_models import reasoning_effort_for
from setpiece.core.progress import emit_progress
from setpiece.intelligence.interface import Intelligence, select_intelligence
from setpiece.intelligence.schemas import AgentRequest
from setpiece.schemas import (
    DEFAULT_INTELLIGENCE_MODELS,
    DEFAULT_VISION_REVIEW_MODELS,
    INTELLIGENCE_MODELS,
    AgentProvider,
    PassageBaseline,
    PregateReport,
    ReasoningEffort,
    ReviewReport,
    SetpieceError,
)


def _model_supports_vision(model_id: str) -> bool:
    for entry in INTELLIGENCE_MODELS:
        if entry.id == model_id:
            return entry.vision
    return True


def _resolve_vision_review_model(review_model: str | None, model: str | None) -> str | None:
    """Pick a vision-capable review model, falling back cleanly when the default build model is text-only."""
    explicit = review_model or model
    if explicit and _model_supports_vision(explicit):
        return explicit
    # If the caller explicitly requested a non-vision model or omitted review_model when default is non-vision,
    # prefer a configured vision-capable provider (Anthropic -> OpenAI -> Gemini flash).
    provider_env = {
        "anthropic": ("ANTHROPIC_API_KEY",),
        "openai": ("OPENAI_API_KEY",),
        "gemini": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
    }
    for candidate in DEFAULT_VISION_REVIEW_MODELS:
        prov = candidate.split("/", 1)[0]
        if any(os.environ.get(var) for var in provider_env.get(prov, ())):
            return candidate
    return DEFAULT_VISION_REVIEW_MODELS[0]


def _collect_review_images(pregate: PregateReport, baselines: list[PassageBaseline]) -> list[Path]:
    paths: list[Path] = []
    for group in (
        pregate.artifacts.desktop_sheets[:2],
        pregate.artifacts.transition_strips[:2],
        pregate.artifacts.notext_sheets[:1],
    ):
        for p in group:
            candidate = Path(p)
            if candidate.is_file():
                paths.append(candidate)
    if pregate.artifacts.portrait_sheet:
        portrait = Path(pregate.artifacts.portrait_sheet)
        if portrait.is_file():
            paths.append(portrait)
    for baseline in baselines:
        ref = Path(baseline.reference_image)
        if ref.is_file():
            paths.append(ref)
    return paths


def _build_review_prompt(
    pregate: PregateReport,
    treatment_text: str,
    fact_sheet_text: str,
    baselines: list[PassageBaseline],
    image_paths: list[Path],
) -> str:
    is_creative = "mode: creative" in fact_sheet_text.lower() or not fact_sheet_text.strip()
    factual_clause = (
        "This project is in CREATIVE mode: do NOT flag missing factual citations or ask for 'illustration' labels."
        if is_creative
        else (
            "FACTUAL/HYBRID MODE: Verify BOTH on-screen captions AND visual assertions against the fact sheet below. "
            "Flag any visual that implies unsupported causality or contradicts the fact sheet even when text is right."
        )
    )
    baseline_block = ""
    if baselines:
        lines = [
            f"- {b.passage_id}: {b.description} (approved take: {b.approved_take}, ref: {Path(b.reference_image).name})"
            for b in baselines
        ]
        baseline_block = (
            "\nHUMAN-APPROVED PASSAGE BASELINES (check for regressions; removing an unwanted overlay/effect is a valid win):\n"
            + "\n".join(lines)
        )

    text_issue_lines = "\n".join(f"  - [{ti.code}] @ {ti.coord}: {ti.message}" for ti in pregate.text_issues[:12])
    text_issues_block = f"\nAUTOMATED TEXT ISSUES:\n{text_issue_lines}\n" if text_issue_lines else ""

    is_study_slice = Path(pregate.html_path).name == "study.html"
    scope_clause = (
        "\nSCOPE NOTICE: This artifact is a Gate 2 Production Study vertical slice (`study.html`), NOT the full piece. "
        "Judge ONLY the beats and seam(s) actually included in this vertical slice. Do NOT file critical or major defects "
        "merely because other planned chapters or codas from `treatment.md` are deferred to `setpiece realize`.\n"
        if is_study_slice
        else ""
    )

    image_index = "\n".join(f"  Image {i + 1}: {p.name}" for i, p in enumerate(image_paths))
    return f"""You are an independent, demanding film & creative director reviewing a Setpiece ({pregate.form}) build.
You did NOT build this piece. Do NOT invent numeric scores (no 1-10) and do NOT issue a pass/fail score gate.
Output ONLY concrete, ranked defects (literal observation FIRST, then flaw, then concrete recommended fix), plus strengths,
a qualitative story-from-pictures summary from the text-hidden (?notext=1) sheet, and any structural limits.
{scope_clause}

IMAGES ATTACHED:
{image_index}

PRE-GATE AUTOMATED FACTS:
- Form: {pregate.form}, size: {pregate.bytes} bytes, ok: {pregate.ok}
- Determinism worst_mean_diff: {pregate.determinism.worst_mean_diff}/255
- Pop events: {len(pregate.pop_events)}, static runs: {len(pregate.static_runs)}, text issues: {len(pregate.text_issues)}
- Audio measured: {pregate.audio.measured}, peak: {pregate.audio.peak}, clipping: {pregate.audio.clipping}
{text_issues_block}

CHECK EVERY LENS:
1. Literal rendering first: describe what is actually visible, never guess from code.
2. Lighting, materials, depth, scale, and late-act craft retention (catch greybox falloff or dim voids).
3. Typography scale, contrast, negative space (flag muddy dark scrim cards, clipping, collisions, tiny unreadable text).
4. Seams & motion strips: flag pops, ghosting, double-exposures, near-plane clips, or repeated template wipes.
5. Portrait (390x844): verify meaningful visual RELATIONSHIPS survive (source/destination, subject/referent), not just one anchor.
6. Subtitle safe-zone clearance (when Cinematic narration is active).
7. {factual_clause}
{baseline_block}

TREATMENT EXCERPT:
{treatment_text[:10000]}

FACT SHEET:
{fact_sheet_text[:14000] if not is_creative else "(creative mode - no factual assertions required)"}

Submit your structured ReviewReport JSON using the submit tool. Leave `defects` empty ONLY if there are genuinely no concrete visual or craft flaws."""


async def review(
    pregate_report: PregateReport,
    project_dir: Path | None = None,
    baselines: list[PassageBaseline] | None = None,
    intelligence: Intelligence | None = None,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    review_model: str | None = None,
    reasoning_effort: ReasoningEffort | None = None,
) -> ReviewReport:
    """Run an independent multi-lens director vision review over `setpiece pregate` captures."""
    chosen_model_arg = _resolve_vision_review_model(review_model, model)
    selected, resolved_model = select_intelligence(
        intelligence, agent_provider, chosen_model_arg, DEFAULT_INTELLIGENCE_MODELS
    )
    effort = reasoning_effort_for(resolved_model, reasoning_effort)
    selected.preflight()

    base_dir = (project_dir or Path(pregate_report.html_path).parent).resolve()
    treatment_path = base_dir / "treatment.md"
    fact_path = base_dir / "fact-sheet.md"
    treatment_text = treatment_path.read_text(encoding="utf-8", errors="replace") if treatment_path.is_file() else ""
    fact_text = fact_path.read_text(encoding="utf-8", errors="replace") if fact_path.is_file() else ""

    active_baselines = baselines or []
    images = _collect_review_images(pregate_report, active_baselines)
    if not images:
        raise SetpieceError(
            code="review-images-missing",
            message="No pregate contact sheets were found on disk to inspect.",
            remedy="Run `setpiece pregate <html_path>` first so desktop, strip, notext, and portrait sheets exist.",
        )

    prompt = _build_review_prompt(pregate_report, treatment_text, fact_text, active_baselines, images)
    emit_progress("review", f"inspecting {len(images)} contact sheet(s) with {resolved_model}")
    request = AgentRequest(
        model=resolved_model,
        initial_message=prompt,
        reasoning_effort=effort,
        images=images,
        output_schema=ReviewReport.model_json_schema(),
        timeout_seconds=None,
    )

    run = await selected.start(request)
    try:
        agent_result = await run.result()
    except asyncio.CancelledError:
        await run.cancel()
        raise

    if agent_result.error or agent_result.output is None:
        raise SetpieceError(
            code="review-failed",
            message=f"Independent vision review did not return a valid report: {agent_result.error or 'empty output'}",
            remedy="Check provider credentials and vision support for the selected model, then retry `setpiece review`.",
        )

    parsed = ReviewReport.model_validate(agent_result.output)
    parsed.review_model = resolved_model
    parsed.sheets_inspected = [str(p) for p in images]
    emit_progress("review", f"finished ({len(parsed.defects)} defect(s))")
    return parsed
