"""Top level entry point for the Setpiece library."""

from pathlib import Path

from setpiece.capabilities.assets import validate_assets as assets_capability
from setpiece.capabilities.build import build as build_capability
from setpiece.capabilities.doctor import doctor as doctor_capability
from setpiece.capabilities.intelligence_models import intelligence_models
from setpiece.capabilities.plan import plan as plan_capability
from setpiece.capabilities.pregate import pregate as pregate_capability
from setpiece.capabilities.realize import realize as realize_capability
from setpiece.capabilities.review import review as review_capability
from setpiece.capabilities.revise import revise as revise_capability
from setpiece.core import manifest
from setpiece.core import skill as skill_module
from setpiece.intelligence.interface import Intelligence
from setpiece.media.interface import ImageBackend, NarrationBackend
from setpiece.schemas import (
    AgentProvider,
    ApprovalProvenance,
    AssetValidationReport,
    BuildReport,
    DoctorReport,
    FormKind,
    GroundingMode,
    IntelligenceModels,
    Manifest,
    PassageBaseline,
    PlanReport,
    PregateReport,
    RealizeReport,
    ReasoningEffort,
    ReviewReport,
    ReviseReport,
    StoryboardHandoff,
)


def doctor() -> DoctorReport:
    """Check local deterministic prerequisites and report actionable install remedies."""
    return doctor_capability.doctor()


def validate_assets(project_or_manifest: Path, require_complete: bool = False) -> AssetValidationReport:
    """Validate a project's `assets.json` manifest, files, hashes, anchors, and image integrity."""
    return assets_capability.validate_assets(project_or_manifest, require_complete=require_complete)


def build(
    project_dir: Path,
    output_path: Path | None = None,
    form: FormKind | None = None,
    target_bytes: int | None = None,
) -> BuildReport:
    """Bundle a project's modular `src/` into one self-contained offline HTML deliverable."""
    return build_capability.build(project_dir, output_path=output_path, form=form, target_bytes=target_bytes)


def pregate(
    html_path: Path,
    review_dir: Path | None = None,
    form: FormKind | None = None,
    fact_sheet: Path | None = None,
    target_bytes: int | None = None,
) -> PregateReport:
    """Run deterministic GPU-Chromium pre-gate checks and build multi-lens visual contact sheets."""
    return pregate_capability.pregate(
        html_path,
        review_dir=review_dir,
        form=form,
        fact_sheet=fact_sheet,
        target_bytes=target_bytes,
    )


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
    """Produce a Gate 0-2 Production Study with fact sheet, art direction, assets.json, seams, and playable slice."""
    return await plan_capability.plan(
        project_dir=project_dir,
        form=form,
        brief=brief,
        storyboard=storyboard,
        sources=sources,
        grounding=grounding,
        narration=narration,
        slice_beats=slice_beats,
        study_approval=study_approval,
        image_backend=image_backend,
        narration_backend=narration_backend,
        intelligence=intelligence,
        agent_provider=agent_provider,
        model=model,
        review_model=review_model,
        reasoning_effort=reasoning_effort,
    )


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
    """Run an independent multi-lens director vision review returning a ranked concrete defect list."""
    return await review_capability.review(
        pregate_report=pregate_report,
        project_dir=project_dir,
        baselines=baselines,
        intelligence=intelligence,
        agent_provider=agent_provider,
        model=model,
        review_model=review_model,
        reasoning_effort=reasoning_effort,
    )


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
    """Run one targeted director polish pass against a ranked defect list, preserving locked assets."""
    return await revise_capability.revise(
        project_dir=project_dir,
        deliverable_path=deliverable_path,
        previous_review=previous_review,
        form=form,
        baselines=baselines,
        target_bytes=target_bytes,
        intelligence=intelligence,
        agent_provider=agent_provider,
        model=model,
        review_model=review_model,
        reasoning_effort=reasoning_effort,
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
    """Realize a complete self-contained Cinematic or Scroll deliverable from a study or direct brief."""
    return await realize_capability.realize(
        project_dir=project_dir,
        form=form,
        brief=brief,
        storyboard=storyboard,
        sources=sources,
        grounding=grounding,
        narration=narration,
        output_path=output_path,
        target_bytes=target_bytes,
        max_revisions=max_revisions,
        human_approved_study=human_approved_study,
        baselines=baselines,
        image_backend=image_backend,
        narration_backend=narration_backend,
        intelligence=intelligence,
        agent_provider=agent_provider,
        model=model,
        review_model=review_model,
        reasoning_effort=reasoning_effort,
    )


def list_intelligence_models() -> IntelligenceModels:
    """The models of the installed agent providers, each with its reasoning efforts, and what runs when given none."""
    return intelligence_models.list_intelligence_models()


def load_manifest() -> Manifest:
    """The tool's manifest as structured data, read from the SMART_TOOL.md shipped inside the package."""
    return manifest.load_manifest()


def skill(capability: str | None = None) -> str:
    """The tool's skill, or the named capability's own skill, wrapped so a reader knows where the tool's files are."""
    return skill_module.skill(capability)


def version() -> str:
    """The installed package's version, from its metadata."""
    return skill_module.version()
