from pathlib import Path
from typing import Any, Literal, NamedTuple

from pydantic import BaseModel, Field, field_validator

ReasoningEffort = Literal["low", "medium", "high", "xhigh", "max"]
AgentProvider = Literal["amplifier-agent"]
# Also the order an agent provider is picked in when none is named.
AGENT_PROVIDERS: tuple[AgentProvider, ...] = ("amplifier-agent",)

DEFAULT_INTELLIGENCE_MODELS: dict[AgentProvider, str] = {
    "amplifier-agent": "gemini/gemini-4-neon",
}
DEFAULT_INTELLIGENCE_REASONING_EFFORT: ReasoningEffort = "high"

FormKind = Literal["cinematic", "scroll"]
GroundingMode = Literal["factual", "hybrid", "creative"]
ApprovalProvenance = Literal["human_approved", "internal_one_shot", "unapproved"]
AssetKind = Literal["plate", "frame_sequence", "mesh_texture", "data_module", "audio_clip", "narration_clip"]
AssetStatus = Literal["planned", "supplied", "generated", "verified", "missing_optional"]
AssetProductionPath = Literal[
    "builtin-shader",
    "builtin-math",
    "generate-plate",
    "generate-narration",
    "caller-supplied",
    "optional-gap",
]
ScrollMotionMode = Literal["frame_sequence", "live_3d", "plate_shader"]


class IntelligenceModel(BaseModel):
    """One model the model-backed capabilities run on, and the reasoning efforts it takes."""

    agent_provider: AgentProvider
    id: str = Field(description="The agent provider's own model ID")
    label: str
    reasoning_efforts: list[ReasoningEffort]
    vision: bool = Field(description="Whether the model can be shown images")


# Vision-capable review models preferred when the default build model does not accept image inputs.
DEFAULT_VISION_REVIEW_MODELS: tuple[str, ...] = (
    "anthropic/claude-opus-5-5",
    "openai/gpt-6.2-sol",
    "anthropic/claude-sonnet-5-5",
    "gemini/gemini-3.8-flash",
)

# The models the model-backed capabilities support and recommend, not a mirror of what an agent provider offers.
INTELLIGENCE_MODELS: tuple[IntelligenceModel, ...] = (
    IntelligenceModel(
        agent_provider="amplifier-agent",
        id="gemini/gemini-4-neon",
        label="Gemini 4 Neon",
        reasoning_efforts=["low", "medium", "high"],
        vision=False,
    ),
    IntelligenceModel(
        agent_provider="amplifier-agent",
        id="gemini/gemini-4-carbon",
        label="Gemini 4 Carbon",
        reasoning_efforts=["low", "medium", "high"],
        vision=False,
    ),
    IntelligenceModel(
        agent_provider="amplifier-agent",
        id="anthropic/claude-opus-5-5",
        label="Claude Opus 5.5",
        reasoning_efforts=["low", "medium", "high", "xhigh", "max"],
        vision=True,
    ),
    IntelligenceModel(
        agent_provider="amplifier-agent",
        id="anthropic/claude-sonnet-5-5",
        label="Claude Sonnet 5.5",
        reasoning_efforts=["low", "medium", "high", "xhigh", "max"],
        vision=True,
    ),
    IntelligenceModel(
        agent_provider="amplifier-agent",
        id="openai/gpt-6.2-sol",
        label="GPT-6.2 Sol",
        reasoning_efforts=["low", "medium", "high", "xhigh", "max"],
        vision=True,
    ),
    IntelligenceModel(
        agent_provider="amplifier-agent",
        id="openai/gpt-6.2-astra",
        label="GPT-6.2 Astra",
        reasoning_efforts=["low", "medium", "high", "xhigh", "max"],
        vision=True,
    ),
)


class IntelligenceChoice(BaseModel):
    """What runs a model-backed capability: the agent provider, the model, and the reasoning effort."""

    agent_provider: AgentProvider
    model: str
    reasoning_effort: ReasoningEffort


class IntelligenceModels(BaseModel):
    """The models to pick from for the model-backed capabilities."""

    models: list[IntelligenceModel] = Field(description="Those of the agent providers that are installed")
    default: IntelligenceChoice = Field(
        description="What a model-backed capability runs with when given no agent provider, model, or reasoning effort"
    )


SEMVER_PATTERN = r"^\d+\.\d+\.\d+$"
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class SetpieceError(Exception):
    """Raised for any failure the library can name and explain how to fix.

    `code` is stable and kebab-case, for a caller to branch on; `message` says what went wrong and `remedy` how to
    fix it.
    """

    def __init__(self, code: str, message: str, remedy: str) -> None:
        super().__init__(code, message, remedy)
        self.code = code
        self.message = message
        self.remedy = remedy

    def __str__(self) -> str:
        return f"{self.message} {self.remedy}"


# region: Manifest


class ManifestRequirement(BaseModel):
    """One environment prerequisite; `install` references documentation, never a command."""

    name: str
    purpose: str
    install: str
    optional: bool = False


class Manifest(BaseModel):
    """The structured form of SMART_TOOL.md."""

    smart_tool_format: int
    name: str = Field(pattern=SLUG_PATTERN)
    version: str = Field(pattern=SEMVER_PATTERN)
    description: str
    use_cases: list[str]
    platforms: list[str]
    requires: list[ManifestRequirement] = Field(default_factory=list)
    body: str = Field(description="The Markdown below the frontmatter: the skill `--help` renders")


# endregion

# region: Skill


class Capability(NamedTuple):
    """One capability of the tool: its line in the skill's capability list and its own skill."""

    name: str
    summary: str
    model_backed: bool
    skill: str  # the capability's skill body, a Markdown file relative to the skill directory
    resources: tuple[str, ...] = ()  # the files and folders that skill refers to, relative to the skill directory


# endregion

# region: Doctor


class ToolCheck(BaseModel):
    """One local prerequisite inspected by `doctor`."""

    name: str
    required: bool
    available: bool
    version: str | None = None
    path: str | None = None
    purpose: str
    remedy: str | None = None


class DoctorReport(BaseModel):
    """Local environment readiness for Setpiece's deterministic and runtime tooling."""

    ok: bool
    checks: list[ToolCheck]


# endregion

# region: Storyboard Handoff & Assets


class StoryboardBeat(BaseModel):
    """One beat in an optional tool-agnostic upstream storyboard handoff."""

    id: str
    title: str
    copy_text: str = Field(default="", description="On-screen or narration copy for this beat")
    visual_intent: str = ""
    facts: list[str] = Field(default_factory=list)
    media_paths: list[str] = Field(default_factory=list)
    notes: str = ""


class StoryboardHandoff(BaseModel):
    """Tool-agnostic optional upstream storyboard payload accepted by `plan` and `realize`."""

    title: str
    summary: str = ""
    audience: str = ""
    grounding: GroundingMode = "factual"
    preferred_form: FormKind | None = None
    beats: list[StoryboardBeat] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


def _coerce_text_field(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join(str(item).strip() for item in value if str(item).strip())
    return str(value)


class AssetSpec(BaseModel):
    """Design and technical constraints for one asset slot."""

    width: int | None = None
    height: int | None = None
    aspect_ratio: str | None = None
    palette_lighting: str = ""
    negative_space_zone: str = ""
    seam_handles: str = ""
    art_direction_rules: str = ""

    @field_validator("palette_lighting", "negative_space_zone", "seam_handles", "art_direction_rules", mode="before")
    @classmethod
    def _normalize_text(cls, value: Any) -> str:
        return _coerce_text_field(value)


class AssetEntry(BaseModel):
    """One slot in a project's open, caller-editable `assets.json` manifest."""

    id: str = Field(pattern=SLUG_PATTERN)
    kind: AssetKind
    role: str
    beat_id: str | None = None
    production_path: AssetProductionPath = "caller-supplied"
    motion_mode: ScrollMotionMode | None = None
    spec: AssetSpec = Field(default_factory=AssetSpec)
    prompt: str = ""
    status: AssetStatus = "planned"
    locked: bool = False
    path: str | None = None
    sha256: str | None = None
    anchors: dict[str, tuple[float, float]] = Field(default_factory=dict)

    @field_validator("prompt", mode="before")
    @classmethod
    def _normalize_prompt(cls, value: Any) -> str:
        return _coerce_text_field(value)


class AssetManifest(BaseModel):
    """Project-level `assets.json` manifest governing caller-supplied and generated assets."""

    schema_version: int = 1
    project: str
    form: FormKind
    grounding: GroundingMode = "factual"
    narration: bool = False
    assets: list[AssetEntry] = Field(default_factory=list)


class AssetValidationIssue(BaseModel):
    """One concrete problem detected while validating an asset slot."""

    asset_id: str
    severity: Literal["error", "warning"]
    code: str
    message: str
    remedy: str


class AssetValidationReport(BaseModel):
    """Result of deterministically validating a project's `assets.json` and files on disk."""

    ok: bool
    manifest_path: str
    total_assets: int
    locked_assets: int
    verified_assets: int
    missing_required: list[str] = Field(default_factory=list)
    issues: list[AssetValidationIssue] = Field(default_factory=list)


# endregion

# region: Build


class BuildReport(BaseModel):
    """Result of bundling a Setpiece project into one self-contained HTML artifact."""

    ok: bool
    output_path: str
    bytes: int
    sha256: str
    form: FormKind
    external_urls: list[str] = Field(default_factory=list)
    advisories: list[str] = Field(default_factory=list)
    target_bytes: int | None = None
    exceeds_target: bool = False


# endregion

# region: Pregate


class FrameMetric(BaseModel):
    """Luminance and variance/entropy statistics for one captured frame."""

    label: str
    coord: float
    mean_luminance: float
    min_luminance: float
    max_luminance: float
    std_luminance: float
    low_info: bool = False
    black_frame: bool = False
    whiteout_frame: bool = False


class PopEvent(BaseModel):
    """Sudden pixel-difference spike between adjacent motion frames."""

    from_label: str
    to_label: str
    from_coord: float
    to_coord: float
    mean_diff: float


class StaticRunEvent(BaseModel):
    """Long consecutive run of near-identical frames inside a motion interval."""

    start_coord: float
    end_coord: float
    frame_count: int


class TextBox(BaseModel):
    """One on-screen string and its viewport bounding box from `window.__textAt`."""

    text: str
    x: float
    y: float
    width: float
    height: float
    kind: str = "overlay"


class TextSnapshot(BaseModel):
    """On-screen text state captured at one timeline or scroll coordinate."""

    coord: float
    items: list[TextBox] = Field(default_factory=list)


class TextCheckIssue(BaseModel):
    """Deterministic issue found via `window.__textAt` (fact match, hold duration, or overlap)."""

    severity: Literal["error", "warning"]
    code: str
    coord: float
    message: str


class AudioMetric(BaseModel):
    """Deterministic OfflineAudioContext measurement for Cinematic builds."""

    measured: bool = False
    peak: float | None = None
    rms_db: float | None = None
    clipping: bool = False
    silences: list[dict[str, float]] = Field(default_factory=list)
    narration_decoded: bool | None = None
    narration_overlap_detected: bool = False
    note: str = ""


class DeterminismCheck(BaseModel):
    """Out-of-order / reverse seek pixel determinism verification."""

    passed: bool
    checkpoints_tested: int
    worst_mean_diff: float
    worst_max_diff: float
    exact_hash_matches: int


class PortraitCheck(BaseModel):
    """Mobile 390x844 capture check and native aspect-ratio verification."""

    passed: bool
    frame_count: int
    sheet_path: str | None = None
    tile_aspect_ratio: float | None = None
    aspect_within_tolerance: bool = True


class PregateArtifacts(BaseModel):
    """Retained visual capture files produced by `setpiece pregate`."""

    review_dir: str
    desktop_sheets: list[str] = Field(default_factory=list)
    transition_strips: list[str] = Field(default_factory=list)
    notext_sheets: list[str] = Field(default_factory=list)
    portrait_sheet: str | None = None
    ui_snapshots: dict[str, str] = Field(default_factory=dict)


class PregateReport(BaseModel):
    """Complete deterministic GPU-Chromium pre-gate verification report."""

    ok: bool
    html_path: str
    form: FormKind
    bytes: int
    page_errors: list[str] = Field(default_factory=list)
    console_errors: list[str] = Field(default_factory=list)
    webgl_errors: list[str] = Field(default_factory=list)
    external_requests: list[str] = Field(default_factory=list)
    controls_checked: dict[str, bool] = Field(default_factory=dict)
    reduced_motion_ok: bool | None = None
    determinism: DeterminismCheck
    portrait: PortraitCheck
    audio: AudioMetric = Field(default_factory=AudioMetric)
    frame_metrics: list[FrameMetric] = Field(default_factory=list)
    pop_events: list[PopEvent] = Field(default_factory=list)
    static_runs: list[StaticRunEvent] = Field(default_factory=list)
    text_issues: list[TextCheckIssue] = Field(default_factory=list)
    advisories: list[str] = Field(default_factory=list)
    failures: list[str] = Field(default_factory=list)
    artifacts: PregateArtifacts


# endregion

# region: Plan, Review, Revise, Realize


class DefectItem(BaseModel):
    """One concrete, ranked defect emitted by independent director vision review."""

    rank: int
    severity: Literal["critical", "major", "minor"]
    passage: str
    frame_ref: str
    literal_observation: str
    flaw: str
    recommended_fix: str
    category: Literal[
        "lighting_material",
        "typography",
        "seam_motion",
        "portrait_relationship",
        "factual_visual",
        "regression",
        "audio_subtitle",
        "chrome_layout",
    ]


class PassageBaseline(BaseModel):
    """Human-approved passage-level baseline used to prevent regressions during `revise`."""

    passage_id: str
    description: str
    approved_take: str
    reference_image: str
    effect_off_allowed: bool = True
    provenance: Literal["human_approved"] = "human_approved"


class ReviewReport(BaseModel):
    """Independent multi-lens director vision review output (ranked defects, no numeric gate)."""

    review_model: str
    sheets_inspected: list[str] = Field(default_factory=list)
    notext_story_summary: str = ""
    defects: list[DefectItem] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    structural_limits: list[str] = Field(default_factory=list)
    baseline_comparisons: list[str] = Field(default_factory=list)
    unverified_boundaries: list[str] = Field(
        default_factory=lambda: [
            "Subjective audio mix balance and voice cadence require human listening.",
            "Live trackpad/scroll feel requires interactive browser playback.",
            "Third-party host Canvas sandbox rendering is not established until observed there.",
        ]
    )


class PlanReport(BaseModel):
    """Output of `setpiece plan` (Gate 0-2 Production Study)."""

    status: Literal["ready", "awaiting_assets", "needs_revision"]
    project_dir: str
    form: FormKind
    grounding: GroundingMode
    study_approval: ApprovalProvenance = "unapproved"
    fact_sheet_path: str
    treatment_path: str
    assets_manifest_path: str
    seams_path: str
    study_html_path: str | None = None
    awaiting_asset_ids: list[str] = Field(default_factory=list)
    critical_defect_count: int = 0
    riskiest_beat: str = ""
    brief_warnings: list[str] = Field(default_factory=list)
    pregate: PregateReport | None = None
    review: ReviewReport | None = None
    next_step: str


class ReviseReport(BaseModel):
    """Output of one targeted director polish pass (`setpiece revise`)."""

    project_dir: str
    deliverable_path: str
    plateau_detected: bool = False
    plateau_reason: str | None = None
    addressed_passages: list[str] = Field(default_factory=list)
    remaining_defects: list[DefectItem] = Field(default_factory=list)
    pregate: PregateReport
    review: ReviewReport


class RealizeReport(BaseModel):
    """Output of `setpiece realize` (full Cinematic or Scroll deliverable)."""

    project_dir: str
    deliverable_path: str
    bytes: int
    sha256: str
    form: FormKind
    grounding: GroundingMode
    study_approval: ApprovalProvenance
    revisions_run: int
    stopped_on_plateau: bool = False
    plateau_reason: str | None = None
    build: BuildReport
    pregate: PregateReport
    review: ReviewReport
    remaining_weaknesses: list[str] = Field(default_factory=list)
    unverified_boundaries: list[str] = Field(default_factory=list)


# endregion


def resolve_project_path(project_dir: Path, relative_or_abs: str) -> Path:
    """Resolve an asset or artifact path relative to a project directory."""
    candidate = Path(relative_or_abs)
    return candidate if candidate.is_absolute() else (project_dir / candidate).resolve()
