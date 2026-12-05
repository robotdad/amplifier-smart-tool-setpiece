"""Top level entry point for the Setpiece library."""

from pathlib import Path

from setpiece.capabilities.assets import validate_assets as assets_capability
from setpiece.capabilities.build import build as build_capability
from setpiece.capabilities.doctor import doctor as doctor_capability
from setpiece.capabilities.intelligence_models import intelligence_models
from setpiece.capabilities.pregate import pregate as pregate_capability
from setpiece.core import manifest
from setpiece.core import skill as skill_module
from setpiece.schemas import (
    AssetValidationReport,
    BuildReport,
    DoctorReport,
    FormKind,
    IntelligenceModels,
    Manifest,
    PregateReport,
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
