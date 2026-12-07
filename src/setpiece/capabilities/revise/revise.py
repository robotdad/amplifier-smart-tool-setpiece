"""Targeted director polish pass (`setpiece revise`) with locked-asset preservation and plateau detection."""

import asyncio
import json
from pathlib import Path

from setpiece.capabilities.assets.validate_assets import load_asset_manifest
from setpiece.capabilities.build.build import build
from setpiece.capabilities.intelligence_models.intelligence_models import reasoning_effort_for
from setpiece.capabilities.pregate.pregate import pregate
from setpiece.capabilities.review.review import review
from setpiece.core.progress import emit_progress
from setpiece.intelligence.interface import Intelligence, select_intelligence, stall_guard_config
from setpiece.intelligence.schemas import AgentRequest, HostWorkspace
from setpiece.runtime.sheets import sha256_file
from setpiece.schemas import (
    DEFAULT_INTELLIGENCE_MODELS,
    AgentProvider,
    FormKind,
    PassageBaseline,
    ReasoningEffort,
    ReviewReport,
    ReviseReport,
    SetpieceError,
    resolve_project_path,
)


def _snapshot_locked_hashes(project_dir: Path) -> dict[str, tuple[Path, str]]:
    manifest_file = project_dir / "assets.json"
    if not manifest_file.is_file():
        return {}
    _, _, manifest = load_asset_manifest(project_dir)
    locked: dict[str, tuple[Path, str]] = {}
    for entry in manifest.assets:
        if entry.locked and entry.path is not None:
            resolved = resolve_project_path(project_dir, entry.path)
            if resolved.is_file():
                locked[entry.id] = (resolved, sha256_file(resolved))
    return locked


def _verify_locked_unchanged(locked_before: dict[str, tuple[Path, str]]) -> None:
    for asset_id, (path, expected_hash) in locked_before.items():
        if not path.is_file() or sha256_file(path) != expected_hash:
            raise SetpieceError(
                code="locked-asset-modified",
                message=f"Locked asset {asset_id!r} at {path} was modified or removed during revision.",
                remedy="Restore the locked asset bytes; Setpiece must never overwrite caller-locked assets.",
            )


def detect_plateau(before: ReviewReport, after: ReviewReport) -> tuple[bool, str | None]:
    """Detect whether a polish pass failed to clear the same passages/defects."""
    before_sig = {d.passage.strip().lower() for d in before.defects if d.severity in ("critical", "major")}
    after_sig = {d.passage.strip().lower() for d in after.defects if d.severity in ("critical", "major")}
    if not before_sig or not after_sig:
        return False, None
    overlap = before_sig & after_sig
    if overlap and len(after_sig) >= len(before_sig) and len(overlap) >= max(1, len(before_sig) // 2):
        return (
            True,
            f"Plateau detected: the same high-severity passage(s) remained flagged after revision ({', '.join(sorted(overlap))}).",
        )
    return False, None


async def revise(
    project_dir: Path,
    deliverable_path: Path,
    previous_review: ReviewReport,
    form: FormKind | None = None,
    baselines: list[PassageBaseline] | None = None,
    target_bytes: int | None = None,
    intelligence: Intelligence | None = None,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    review_model: str | None = None,
    reasoning_effort: ReasoningEffort | None = None,
) -> ReviseReport:
    """Execute one targeted director polish pass against a ranked defect list, then rebuild and re-verify."""
    resolved_dir = project_dir.resolve()
    resolved_html = deliverable_path.resolve()
    locked_before = _snapshot_locked_hashes(resolved_dir)

    selected, resolved_model = select_intelligence(intelligence, agent_provider, model, DEFAULT_INTELLIGENCE_MODELS)
    effort = reasoning_effort_for(resolved_model, reasoning_effort)
    selected.preflight()

    active_baselines = baselines or []
    defects_json = json.dumps([d.model_dump(mode="json") for d in previous_review.defects], indent=2)
    baseline_note = ""
    if active_baselines:
        baseline_note = (
            "\nPROTECT THESE HUMAN-APPROVED PASSAGES (never regress them; removing a bad overlay/effect is a valid win):\n"
            + "\n".join(
                f"- {b.passage_id}: {b.description} (approved take: {b.approved_take})" for b in active_baselines
            )
        )

    prompt = f"""You are running ONE focused director polish pass on the Setpiece project in {resolved_dir}.
Fix EVERY concrete defect listed below inside `src/` without breaking working passages or modifying ANY locked file in `assets.json`.
Remember: removing a harmful procedural overlay or simplifying a weak effect is a valid win when it restores clarity.
{baseline_note}

RANKED DEFECTS TO FIX:
{defects_json}

After editing `src/` directly in place, stop immediately and summarize briefly what you changed per passage. Do NOT copy `src/` to `/tmp`, do NOT build your own Playwright screenshot/pixel-inspection harness or loop, and do NOT run git push — Setpiece automatically runs `build`, GPU-Chromium `pregate`, and independent vision `review` right after you stop."""

    emit_progress("revise", f"polishing {len(previous_review.defects)} defect(s) with {resolved_model}")
    rev_calls, rev_idle = stall_guard_config(default_tool_calls=50, default_idle_seconds=900)
    request = AgentRequest(
        model=resolved_model,
        initial_message=prompt,
        reasoning_effort=effort,
        workspace=HostWorkspace(path=resolved_dir),
        timeout_seconds=None,
        stall_tool_calls=rev_calls,
        stall_idle_seconds=rev_idle,
        progress_subpath="src",
    )
    run = await selected.start(request)
    try:
        res = await run.result()
    except asyncio.CancelledError:
        await run.cancel()
        raise

    if res.error:
        raise SetpieceError(
            code="revise-failed",
            message=f"Revision pass failed: {res.error}",
            remedy="Inspect the workspace edits and retry `setpiece revise`.",
        )

    _verify_locked_unchanged(locked_before)

    emit_progress("revise", f"rebuilding {resolved_html.name} and running pregate")
    build_rep = build(resolved_dir, output_path=resolved_html, form=form, target_bytes=target_bytes)
    pre_rep = pregate(
        Path(build_rep.output_path),
        review_dir=resolved_dir / "review",
        form=build_rep.form,
        target_bytes=target_bytes,
    )
    new_review = await review(
        pre_rep,
        project_dir=resolved_dir,
        baselines=active_baselines,
        intelligence=intelligence,
        agent_provider=agent_provider,
        model=model,
        review_model=review_model,
        reasoning_effort=reasoning_effort,
    )

    plateau, reason = detect_plateau(previous_review, new_review)
    before_passages = {d.passage for d in previous_review.defects}
    after_passages = {d.passage for d in new_review.defects}
    addressed = sorted(before_passages - after_passages)
    emit_progress("revise", f"complete (remaining={len(new_review.defects)}, plateau={plateau})")

    return ReviseReport(
        project_dir=str(resolved_dir),
        deliverable_path=build_rep.output_path,
        plateau_detected=plateau,
        plateau_reason=reason,
        addressed_passages=addressed,
        remaining_defects=new_review.defects,
        pregate=pre_rep,
        review=new_review,
    )
