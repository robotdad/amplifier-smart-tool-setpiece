"""Top level entry point for the Setpiece library."""

from setpiece.capabilities.intelligence_models import intelligence_models
from setpiece.core import manifest
from setpiece.core import skill as skill_module
from setpiece.schemas import IntelligenceModels, Manifest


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
