"""Skill: what the tool tells an agent that has decided to drive it."""

from importlib.metadata import metadata
from importlib.metadata import version as distribution_version
from pathlib import Path

from setpiece.core.manifest import MANIFEST_PATH, load_manifest
from setpiece.schemas import Capability, SetpieceError

DISTRIBUTION = "setpiece"

# One table drives the skill's capability list, so it cannot drift from what the CLI exposes.
# Every capability added to the library gets a row here, naming the capability's own skill:
# the Markdown in the `skills/` folder beside its code, at `capabilities/<name>/skills/skill_<capability>.md`.
CAPABILITIES = (
    Capability(
        "manifest", "Print the tool's manifest as JSON.", model_backed=False, skill="core/skills/skill_manifest.md"
    ),
    Capability(
        "list-intelligence-models",
        "Print the models the model-backed capabilities run on, with their reasoning efforts, as JSON.",
        model_backed=False,
        skill="capabilities/intelligence_models/skills/skill_list_intelligence_models.md",
    ),
    Capability(
        "doctor",
        "Check local prerequisites (Node, esbuild, Playwright, Pillow, ffmpeg, amplifier-agent).",
        model_backed=False,
        skill="capabilities/doctor/skills/skill_doctor.md",
    ),
    Capability(
        "validate-assets",
        "Validate a project's assets.json manifest, files, hashes, anchors, and image integrity.",
        model_backed=False,
        skill="capabilities/assets/skills/skill_validate_assets.md",
    ),
    Capability(
        "build",
        "Bundle a project's modular src/ into a self-contained single-file offline HTML deliverable.",
        model_backed=False,
        skill="capabilities/build/skills/skill_build.md",
    ),
    Capability(
        "pregate",
        "Run deterministic GPU-Chromium QA checks and generate multi-lens review contact sheets.",
        model_backed=False,
        skill="capabilities/pregate/skills/skill_pregate.md",
    ),
    Capability(
        "plan",
        "Produce a Gate 0-2 Production Study (fact sheet, art direction, assets.json, seams, playable slice).",
        model_backed=True,
        skill="capabilities/plan/skills/skill_plan.md",
    ),
    Capability(
        "realize",
        "Build a complete self-contained Cinematic or Scroll HTML deliverable from a study or direct brief.",
        model_backed=True,
        skill="capabilities/realize/skills/skill_realize.md",
    ),
    Capability(
        "review",
        "Run an independent multi-lens director vision review returning a ranked concrete defect list.",
        model_backed=True,
        skill="capabilities/review/skills/skill_review.md",
    ),
    Capability(
        "revise",
        "Execute one targeted director polish pass preserving locked assets and detecting plateaus.",
        model_backed=True,
        skill="capabilities/revise/skills/skill_revise.md",
    ),
)

# Paths relative to the skill directory. Both ship inside the package, so both resolve after installation.
SKILL_RESOURCES = ("SMART_TOOL.md", "lib.py")


def skill_directory() -> Path:
    """The installed package root, resolved at runtime, where the tool's own files live."""
    return MANIFEST_PATH.parent.resolve()


def version() -> str:
    """The installed package's version, from its metadata."""
    return distribution_version(DISTRIBUTION)


def repository_url() -> str | None:
    """The tool's canonical source, from the package metadata, or None when the package declares none."""
    for entry in metadata(DISTRIBUTION).get_all("Project-URL") or []:
        label, _, url = str(entry).partition(",")
        if label.strip().lower() == "repository":
            return url.strip()
    return None


def capability(name: str) -> Capability:
    """The capability that answers to `name`, as the skill and the CLI both present it."""
    for entry in CAPABILITIES:
        if entry.name == name:
            return entry
    known = ", ".join(entry.name for entry in CAPABILITIES)
    raise SetpieceError(
        code="unknown-capability",
        message=f"'{name}' is not a capability of this tool.",
        remedy=f"Name one of: {known}.",
    )


def skill_resources() -> list[str]:
    """The files the skill lists, as paths relative to the skill directory."""
    return _installed(SKILL_RESOURCES)


def skill(capability: str | None = None) -> str:
    """The tool's skill, or one capability's skill when named."""
    if capability is None:
        return _tool_skill()
    return _capability_skill(capability)


def _tool_skill() -> str:
    """The tool's skill: the manifest body, the capability list, and where the tool's files are."""
    manifest = load_manifest()
    body = [
        manifest.body,
        "",
        "## Capabilities",
        "",
        f"Each has its own skill: `{manifest.name} <capability> --help`.",
        "",
    ]
    for entry in CAPABILITIES:
        kind = "model-backed" if entry.model_backed else "deterministic"
        body.append(f"- `{entry.name}` [{kind}] -- {entry.summary}")
    return _document(manifest.name, [], manifest.name, body, skill_resources())


def _capability_skill(name: str) -> str:
    """One capability's skill: the same shape as the tool's, scoped to what it takes, returns, and fails on."""
    entry = capability(name)
    tool = load_manifest().name
    # The body and the resources are checked together, so neither can name a file the package does not ship.
    body_path, *resources = _installed((entry.skill, *entry.resources))
    kind = "Model-backed." if entry.model_backed else "Deterministic."
    body = [kind, "", (skill_directory() / body_path).read_text(encoding="utf-8").strip()]
    return _document(
        f"{tool} {entry.name}",
        [f"Part of `{tool}`; `{tool} --help` is the tool's skill."],
        f"{tool} {entry.name}",
        body,
        resources,
    )


def _document(name: str, header: list[str], heading: str, body: list[str], resources: list[str]) -> str:
    """Render one skill, so the tool's and a capability's cannot drift apart in shape."""
    repository = repository_url()
    lines = [f'<skill_content name="{name}">', f"Skill directory: {skill_directory()}"]
    # A caller that can run the tool cannot always read its files, so the canonical source stands in for them.
    if repository:
        lines.append(f"Repository: {repository}")
    lines.append(f"Version: {version()}")
    lines.append("Relative paths in this skill are relative to the skill directory.")
    lines += header
    lines += ["", f"# {heading}", "", *body]
    if resources:
        lines += ["", "<skill_resources>"]
        lines += [f"  <file>{path}</file>" for path in resources]
        lines.append("</skill_resources>")
    lines.append("</skill_content>")
    return "\n".join(lines)


def _installed(paths: tuple[str, ...]) -> list[str]:
    """The given paths, checked against the installed package so a skill can never name a path that is not there."""
    root = skill_directory()
    missing = [path for path in paths if not (root / path).exists()]
    if missing:
        raise SetpieceError(
            code="skill-file-missing",
            message=f"The skill names paths that are not in the installed package: {', '.join(missing)}.",
            remedy=f"Ship them under {root} or drop them from the skill.",
        )
    return list(paths)
