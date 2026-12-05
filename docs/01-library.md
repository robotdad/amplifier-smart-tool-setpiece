# Library Reference

Every capability of Setpiece lives in `setpiece.lib`. The CLI and any future surface are thin wrappers over it. Failures the library can name raise `SetpieceError` (`code`, `message`, `remedy`).

## Deterministic capabilities (no model credentials required)

```python
def doctor() -> DoctorReport
def load_manifest() -> Manifest
def list_intelligence_models() -> IntelligenceModels
def skill(capability: str | None = None) -> str
def version() -> str

def validate_assets(project_or_manifest: Path, require_complete: bool = False) -> AssetValidationReport

def build(
    project_dir: Path,
    output_path: Path | None = None,
    form: FormKind | None = None,
    target_bytes: int | None = None,
) -> BuildReport

def pregate(
    html_path: Path,
    review_dir: Path | None = None,
    form: FormKind | None = None,
    fact_sheet: Path | None = None,
    target_bytes: int | None = None,
) -> PregateReport
```

- `doctor()` checks `node`, `esbuild`, `playwright`, `pillow`, plus optional `ffmpeg` and `amplifier-agent`.
- `validate_assets()` verifies `assets.json` schema, files on disk, SHA-256 hashes, image decoding/dimensions, frame-sequence directories, audio extensions, and normalized `[0, 1]` anchor coordinates.
- `build()` bundles modular `src/` via `esbuild` into one zero-network HTML artifact and rejects external runtime URLs.
- `pregate()` runs GPU-Chromium capture (`?capture=1`, `?notext=1`, `390x844` true-aspect portrait, dense seam strips, `window.__textAt` quote/overlap checks, fine-step pop/static scan, reverse determinism, and optional `OfflineAudioContext` audio probe).

## Model-backed capabilities (`async def`, via `Intelligence`)

Default model: `gemini/gemini-4-neon` with `reasoning_effort="high"` through `amplifier-agent`. Callers can inject a custom `Intelligence`, `ImageBackend`, or `NarrationBackend`, override `model` (`<provider>/<model>`), or pass a distinct `review_model` for independent vision review.

```python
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
) -> PlanReport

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
) -> RealizeReport

async def review(
    pregate_report: PregateReport,
    project_dir: Path | None = None,
    baselines: list[PassageBaseline] | None = None,
    intelligence: Intelligence | None = None,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    review_model: str | None = None,
    reasoning_effort: ReasoningEffort | None = None,
) -> ReviewReport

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
) -> ReviseReport
```

All schemas live in `setpiece.schemas`; pluggable media interfaces (`ImageBackend`, `NarrationBackend`) live in `setpiece.media.interface`.
