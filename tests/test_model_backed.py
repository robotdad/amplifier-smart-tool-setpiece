"""Contract tests for model-backed capabilities (`plan`, `review`, `revise`, `realize`) using fake Intelligence."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from PIL import Image
import pytest

from setpiece import lib
from setpiece.capabilities.revise.revise import detect_plateau
from setpiece.intelligence.schemas import AgentEvent, AgentRequest, AgentResult, Steering
from setpiece.runtime.sheets import sha256_file
from setpiece.schemas import AssetEntry, AssetManifest, DefectItem, ReviewReport, SetpieceError


class _ScriptedRun:
    def __init__(self, result: AgentResult) -> None:
        self._result = result
        self.session_id = "fake-session-1"

    async def events(self) -> AsyncIterator[AgentEvent]:
        if False:
            yield AgentEvent(kind="terminal", text="")

    async def steer(self, message: str) -> None:
        return None

    async def cancel(self) -> None:
        return None

    async def result(self) -> AgentResult:
        return self._result


class _ScriptedIntelligence:
    """In-memory Intelligence double capturing requests and executing workspace side-effects."""

    implementation = "fake-intelligence"
    steering: Steering = "restart"

    def __init__(self, handlers: list[Any]) -> None:
        self._handlers = list(handlers)
        self.requests: list[AgentRequest] = []

    def preflight(self) -> None:
        return None

    async def start(self, request: AgentRequest) -> _ScriptedRun:
        self.requests.append(request)
        handler = self._handlers.pop(0)
        return _ScriptedRun(handler(request))


def _write_minimal_scroll_src(project_dir: Path, headline: str = "Slice Title") -> None:
    src = project_dir / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "styles.css").write_text(
        "body{margin:0;background:linear-gradient(120deg,#162032,#b98c44);color:#fff;min-height:200vh;}"
        ".notext .txt{display:none;}",
        encoding="utf-8",
    )
    (src / "main.js").write_text(
        f"""
const params = new URLSearchParams(location.search);
if (params.get('notext') === '1') document.body.classList.add('notext');
const app = document.getElementById('app');
const box = document.createElement('div');
box.style.cssText = 'position:fixed;inset:0;padding:8vw;display:flex;flex-direction:column;gap:20px;';
const art = document.createElement('div');
art.style.cssText = 'width:160px;height:160px;border-radius:50%;background:radial-gradient(circle,#f4d084,#1d334a);';
const h1 = document.createElement('h1');
h1.className = 'txt';
h1.textContent = {headline!r};
box.append(art, h1);
app.appendChild(box);
window.__seek = (u) => {{ art.style.transform = `translateX(${{Math.round(u * 100)}}px)`; }};
window.__settle = () => {{}};
window.__textAt = () => [{{ text: h1.textContent, x: 40, y: 240, width: 240, height: 40, kind: 'h1' }}];
window.__ready = true;
""",
        encoding="utf-8",
    )


def _write_plate(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 400), (30, 60, 90)).save(path, format="WEBP")
    return sha256_file(path)


async def test_plan_returns_awaiting_assets_when_scroll_plate_missing_and_no_image_backend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    def gate1(req: AgentRequest) -> AgentResult:
        assert req.workspace is not None
        p = req.workspace.path
        (p / "fact-sheet.md").write_text("# Grounding\n\nmode: creative\n", encoding="utf-8")
        (p / "treatment.md").write_text("# Treatment\n\nBeat 1 and Beat 2.\n", encoding="utf-8")
        (p / "seams.md").write_text("# Seams\n\nSeam 1 -> 2.\n", encoding="utf-8")
        manifest = AssetManifest(
            project="tides",
            form="scroll",
            grounding="creative",
            assets=[
                AssetEntry(
                    id="plate-01-harbor",
                    kind="plate",
                    role="Riskiest harbor beat",
                    production_path="generate-plate",
                    motion_mode="plate_shader",
                    prompt="Architectural twilight harbor plate",
                )
            ],
        )
        (p / "assets.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        return AgentResult(output={"riskiest_beat": "beat-2", "slice_asset_ids": ["plate-01-harbor"]})

    fake = _ScriptedIntelligence([gate1])
    report = await lib.plan(tmp_path, form="scroll", brief="Harbor tides", grounding="creative", intelligence=fake)

    assert report.status == "awaiting_assets"
    assert report.awaiting_asset_ids == ["plate-01-harbor"]
    assert report.study_html_path is None
    assert "assets.json" in report.next_step


async def test_realize_fails_loud_with_two_remedies_when_required_assets_unfilled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    (tmp_path / "fact-sheet.md").write_text("# Grounding\n\nmode: creative\n", encoding="utf-8")
    (tmp_path / "treatment.md").write_text("# Treatment\n", encoding="utf-8")
    (tmp_path / "seams.md").write_text("# Seams\n", encoding="utf-8")
    manifest = AssetManifest(
        project="tides",
        form="scroll",
        grounding="creative",
        assets=[
            AssetEntry(
                id="plate-01-harbor",
                kind="plate",
                role="Harbor",
                production_path="generate-plate",
                prompt="Twilight harbor",
            )
        ],
    )
    (tmp_path / "assets.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    fake = _ScriptedIntelligence([])
    with pytest.raises(SetpieceError) as exc:
        await lib.realize(tmp_path, form="scroll", intelligence=fake)

    assert exc.value.code == "missing-required-assets"
    assert "assets.json" in exc.value.remedy
    assert "ImageBackend" in exc.value.remedy


async def test_realize_preserves_locked_asset_uses_review_model_and_records_one_shot_provenance(
    tmp_path: Path,
) -> None:
    plate_file = tmp_path / "assets" / "locked-plate.webp"
    locked_hash = _write_plate(plate_file)
    (tmp_path / "fact-sheet.md").write_text("# Grounding\n\nmode: creative\n", encoding="utf-8")
    (tmp_path / "treatment.md").write_text("# Treatment\n", encoding="utf-8")
    (tmp_path / "seams.md").write_text("# Seams\n", encoding="utf-8")
    manifest = AssetManifest(
        project="demo",
        form="scroll",
        grounding="creative",
        assets=[
            AssetEntry(
                id="plate-01-locked",
                kind="plate",
                role="Locked hero",
                production_path="caller-supplied",
                motion_mode="plate_shader",
                status="supplied",
                locked=True,
                path="assets/locked-plate.webp",
                sha256=locked_hash,
            )
        ],
    )
    (tmp_path / "assets.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    def realize_handler(req: AgentRequest) -> AgentResult:
        assert req.workspace is not None
        _write_minimal_scroll_src(req.workspace.path, headline="Realized Scene Overview - Scroll Reading Edition")
        return AgentResult(text="built src")

    def review_handler(req: AgentRequest) -> AgentResult:
        assert req.model == "anthropic/claude-opus-5-5"
        assert len(req.images) >= 3
        return AgentResult(
            output=ReviewReport(
                review_model=req.model,
                notext_story_summary="Circle moves smoothly across warm twilight backdrop.",
                defects=[],
                strengths=["Clean composition and contrast."],
            ).model_dump(mode="json")
        )

    fake = _ScriptedIntelligence([realize_handler, review_handler])
    rep = await lib.realize(
        tmp_path,
        form="scroll",
        human_approved_study=True,
        max_revisions=1,
        intelligence=fake,
        model="gemini/gemini-4-neon",
        review_model="anthropic/claude-opus-5-5",
    )

    assert rep.study_approval == "human_approved"
    assert rep.revisions_run == 0  # skipped early since 0 defects
    assert sha256_file(plate_file) == locked_hash
    assert rep.pregate.ok is True
    assert fake.requests[0].model == "gemini/gemini-4-neon"
    assert fake.requests[1].model == "anthropic/claude-opus-5-5"


def test_detect_plateau_flags_unchanged_high_severity_passages() -> None:
    defect = DefectItem(
        rank=1,
        severity="major",
        passage="Scene 5 canyon",
        frame_ref="d012",
        literal_observation="Flat grey rock mesh.",
        flaw="Looks like untextured clay.",
        recommended_fix="Add stratified rock shader.",
        category="lighting_material",
    )
    before = ReviewReport(review_model="gemini/gemini-4-neon", defects=[defect])
    after = ReviewReport(review_model="gemini/gemini-4-neon", defects=[defect])

    plateau, reason = detect_plateau(before, after)
    assert plateau is True
    assert reason is not None
    assert "scene 5 canyon" in reason.lower()


def test_review_auto_selects_vision_model_when_build_model_is_text_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from setpiece.capabilities.review.review import _resolve_vision_review_model

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    assert _resolve_vision_review_model(None, "gemini/gemini-4-neon") == "anthropic/claude-opus-5-5"
    assert _resolve_vision_review_model("openai/gpt-6.2-sol", "gemini/gemini-4-neon") == "openai/gpt-6.2-sol"
