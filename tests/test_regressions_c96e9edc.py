"""Regression tests covering the four production-study friction bugs surfaced in real-world usage."""

import base64
from collections.abc import AsyncIterator
import io
from pathlib import Path
from typing import Any

from PIL import Image
import pytest

from setpiece import lib
from setpiece.intelligence.schemas import AgentEvent, AgentRequest, AgentResult, Steering
from setpiece.media.backends import GeminiImageBackend
from setpiece.media.interface import fulfill_asset_slots
from setpiece.schemas import AssetEntry, AssetManifest, DefectItem, ReviewReport, SetpieceError


class _ScriptedRun:
    def __init__(self, result: AgentResult) -> None:
        self._result = result
        self.session_id = "reg-session-1"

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
    implementation = "fake-intelligence"
    steering: Steering = "restart"

    def __init__(self, handlers: list[Any]) -> None:
        self._handlers = list(handlers)

    def preflight(self) -> None:
        return None

    async def start(self, request: AgentRequest) -> _ScriptedRun:
        return _ScriptedRun(self._handlers.pop(0)(request))


def _write_scroll_src(project_dir: Path) -> None:
    src = project_dir / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "styles.css").write_text(
        "body{margin:0;background:linear-gradient(120deg,#162032,#b98c44);color:#fff;min-height:240vh;}"
        ".notext .txt{display:none;}",
        encoding="utf-8",
    )
    (src / "main.js").write_text(
        """
const params = new URLSearchParams(location.search);
if (params.get('notext') === '1') document.body.classList.add('notext');
const app = document.getElementById('app');
const box = document.createElement('div');
box.style.cssText = 'position:fixed;inset:0;padding:8vw;display:flex;flex-direction:column;gap:20px;';
const art = document.createElement('div');
art.style.cssText = 'width:160px;height:160px;border-radius:50%;background:radial-gradient(circle,#f4d084,#1d334a);';
const h1 = document.createElement('h1');
h1.className = 'txt';
h1.textContent = 'Study Opening';
const toggle = document.createElement('button');
toggle.textContent = 'Preview motion';
box.append(art, h1, toggle);
app.appendChild(box);
window.__seek = (u) => { art.style.transform = `translateX(${Math.round(u * 100)}px)`; };
window.__settle = () => {};
window.__textAt = () => [{ text: h1.textContent, x: 40, y: 240, width: 240, height: 40, kind: 'h1' }];
window.__ready = true;
""",
        encoding="utf-8",
    )


def test_pregate_catches_collapsed_100vh_reduced_motion_and_passes_scrollable_with_toggle(tmp_path: Path) -> None:
    """Fix 1: Scroll pregate must fail a frozen 100vh reduced-motion collapse and verify Preview motion toggle."""
    broken_html = tmp_path / "collapsed.html"
    broken_html.write_text(
        """<!doctype html>
<html><head><meta charset="utf-8"><style>
body { margin: 0; background: #f5f1e8; color: #181c22; }
.scroll-track { height: 340vh; }
.stage { position: sticky; top: 0; height: 100vh; padding: 40px; }
@media (prefers-reduced-motion: reduce) { .scroll-track { height: 100vh; } }
</style></head>
<body>
<div class="scroll-track"><div class="stage">
  <div id="art" style="width:160px;height:160px;background:#177370;border-radius:12px;"></div>
  <h1>The model is not the whole service.</h1>
  <button>Intact Window</button><button>Mid-Cutaway 50%</button><button>Exploded Cutaway</button>
</div></div>
<script>
const art = document.getElementById('art');
window.__seek = (u) => { art.style.transform = `translateX(${Math.round(u * 80)}px)`; };
window.__settle = () => {};
window.__textAt = () => [{ text: 'The model is not the whole service.', x: 40, y: 220, width: 320, height: 32, kind: 'h1' }];
window.__ready = true;
</script></body></html>""",
        encoding="utf-8",
    )
    bad = lib.pregate(broken_html, review_dir=tmp_path / "rev_bad", form="scroll")
    assert bad.ok is False
    assert bad.reduced_motion_ok is False
    assert bad.controls_checked["reduced_motion_scrollable"] is False
    assert any("prefers-reduced-motion" in f for f in bad.failures)

    good_html = tmp_path / "scrollable.html"
    good_html.write_text(
        """<!doctype html>
<html><head><meta charset="utf-8"><style>
body { margin: 0; background: #f5f1e8; color: #181c22; }
.scroll-track { height: 300vh; }
.stage { position: sticky; top: 0; height: 100vh; padding: 40px; }
@media (prefers-reduced-motion: reduce) { .scroll-track { height: auto; min-height: 220vh; } .stage { position: static; } }
</style></head>
<body>
<div class="scroll-track"><div class="stage">
  <div id="art" style="width:160px;height:160px;background:#177370;border-radius:12px;"></div>
  <h1>The model is not the whole service.</h1>
  <button type="button">Preview motion</button>
</div></div>
<script>
const art = document.getElementById('art');
window.__seek = (u) => { art.style.transform = `translateX(${Math.round(u * 80)}px)`; };
window.__settle = () => {};
window.__textAt = () => [{ text: 'The model is not the whole service.', x: 40, y: 220, width: 320, height: 32, kind: 'h1' }];
window.__ready = true;
</script></body></html>""",
        encoding="utf-8",
    )
    good = lib.pregate(good_html, review_dir=tmp_path / "rev_good", form="scroll")
    assert good.ok is True
    assert good.reduced_motion_ok is True
    assert good.controls_checked["reduced_motion_scrollable"] is True
    assert good.controls_checked["reduced_motion_toggle"] is True
    assert not any("Preview motion" in adv for adv in good.advisories)


async def test_plan_returns_needs_revision_on_critical_defects_and_emits_stderr_progress(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fix 2 & Fix 4: `plan` returns status='needs_revision' on critical review defects and logs progress to stderr."""

    def gate1(req: AgentRequest) -> AgentResult:
        assert req.workspace is not None
        p = req.workspace.path
        (p / "fact-sheet.md").write_text("# Grounding\n\nmode: creative\n", encoding="utf-8")
        (p / "treatment.md").write_text("# Treatment\n\nOpening and cutaway.\n", encoding="utf-8")
        (p / "seams.md").write_text("# Seams\n\nSeam 1 -> 2.\n", encoding="utf-8")
        manifest = AssetManifest(project="cutaway", form="scroll", grounding="creative", assets=[])
        (p / "assets.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        return AgentResult(output={"riskiest_beat": "beat-02-cutaway", "slice_asset_ids": []})

    def gate2(req: AgentRequest) -> AgentResult:
        assert req.workspace is not None
        _write_scroll_src(req.workspace.path)
        return AgentResult(text="built slice")

    def review_handler(req: AgentRequest) -> AgentResult:
        return AgentResult(
            output=ReviewReport(
                review_model=req.model,
                notext_story_summary="Front window is blank.",
                defects=[
                    DefectItem(
                        rank=1,
                        severity="critical",
                        passage="Beat 01 intact window",
                        frame_ref="d000",
                        literal_observation="The front window is a fully blank cream rectangle.",
                        flaw="No chat content is visible.",
                        recommended_fix="Render chat content onto the front plane.",
                        category="chrome_layout",
                    )
                ],
            ).model_dump(mode="json")
        )

    fake = _ScriptedIntelligence([gate1, gate2, review_handler])
    rep = await lib.plan(
        tmp_path,
        form="scroll",
        brief="Exploded chat window",
        grounding="creative",
        intelligence=fake,
        review_model="anthropic/claude-opus-5-5",
    )
    captured = capsys.readouterr()

    assert rep.status == "needs_revision"
    assert rep.critical_defect_count == 1
    assert "setpiece revise" in rep.next_step
    assert "[setpiece] plan:" in captured.err
    assert "[setpiece] pregate:" in captured.err
    assert "[setpiece] review:" in captured.err
    assert captured.out == ""


async def test_data_module_never_blocks_plan_and_image_failure_degrades_to_awaiting_assets(tmp_path: Path) -> None:
    """Fix 3a & 3b: `data_module` with caller-supplied normalizes to builtin-math; image error hands back awaiting_assets."""

    class _FlakyImageBackend:
        name = "flaky-image"

        async def generate(
            self, prompt: str, output_path: Path, width: int | None = None, height: int | None = None
        ) -> Path:
            if "slab" in output_path.name:
                raise SetpieceError(
                    code="image-generation-empty",
                    message="Gemini image generation returned no image bytes.",
                    remedy="Supply manually.",
                )
            output_path.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (320, 180), (245, 241, 232)).save(output_path, format="WEBP")
            return output_path

    def gate1(req: AgentRequest) -> AgentResult:
        assert req.workspace is not None
        p = req.workspace.path
        (p / "fact-sheet.md").write_text("# Grounding\n\nmode: creative\n", encoding="utf-8")
        (p / "treatment.md").write_text("# Treatment\n", encoding="utf-8")
        (p / "seams.md").write_text("# Seams\n", encoding="utf-8")
        manifest = AssetManifest(
            project="chat-reveal",
            form="scroll",
            grounding="creative",
            assets=[
                AssetEntry(
                    id="plate-01-gallery",
                    kind="plate",
                    role="Backdrop",
                    production_path="generate-plate",
                    prompt="Warm ivory studio backdrop",
                ),
                AssetEntry(
                    id="tex-02-opaque-slab-grain",
                    kind="mesh_texture",
                    role="Slab grain",
                    production_path="generate-plate",
                    prompt="Dark obsidian matte slate texture",
                ),
                AssetEntry(
                    id="data-00-chat-content-fixture",
                    kind="data_module",
                    role="Internal fixture",
                    production_path="caller-supplied",
                ),
            ],
        )
        (p / "assets.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        return AgentResult(
            output={
                "riskiest_beat": "beat-02",
                "slice_asset_ids": [
                    "plate-01-gallery",
                    "tex-02-opaque-slab-grain",
                    "data-00-chat-content-fixture",
                ],
            }
        )

    fake = _ScriptedIntelligence([gate1])
    rep = await lib.plan(
        tmp_path,
        form="scroll",
        brief="Chat reveal",
        grounding="creative",
        image_backend=_FlakyImageBackend(),
        intelligence=fake,
    )

    assert rep.status == "awaiting_assets"
    # Only the failed texture slot awaits assets; plate-01 was saved and data_module did NOT block!
    assert rep.awaiting_asset_ids == ["tex-02-opaque-slab-grain"]
    assert "Gemini image generation returned no image bytes." in rep.next_step
    assert (tmp_path / "assets" / "plates" / "plate-01-gallery.webp").is_file()

    # Verify normalized manifest has plate-01 generated and data_module promoted to builtin-math
    saved = AssetManifest.model_validate_json((tmp_path / "assets.json").read_text(encoding="utf-8"))
    by_id = {a.id: a for a in saved.assets}
    assert by_id["plate-01-gallery"].status == "generated"
    assert by_id["data-00-chat-content-fixture"].production_path == "builtin-math"

    # Also verify standalone fulfill_asset_slots handles data_module cleanly
    extra = AssetManifest(
        project="dm",
        form="scroll",
        assets=[
            AssetEntry(id="data-inline", kind="data_module", role="Fixture", production_path="caller-supplied"),
        ],
    )
    unfilled = await fulfill_asset_slots(tmp_path, extra, fail_on_missing=False)
    assert unfilled == []


async def test_gemini_image_backend_retries_once_on_empty_inline_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fix 3c: GeminiImageBackend retries once with a clarified prompt when first 200 response has no image bytes."""
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key")
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (20, 24, 30)).save(buf, format="PNG")
    b64_png = base64.b64encode(buf.getvalue()).decode("ascii")

    calls: list[dict[str, Any]] = []

    class _FakeResp:
        def __init__(self, payload: dict[str, Any]) -> None:
            self.status_code = 200
            self._payload = payload
            self.text = ""

        def json(self) -> dict[str, Any]:
            return self._payload

    class _FakeClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> "_FakeClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def post(self, url: str, json: dict[str, Any]) -> _FakeResp:
            calls.append(json)
            if len(calls) == 1:
                return _FakeResp({"candidates": [{"content": {"parts": [{"text": "refused"}]}}]})
            return _FakeResp(
                {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": b64_png}}]}}]}
            )

    monkeypatch.setattr("setpiece.media.backends.httpx.AsyncClient", _FakeClient)
    backend = GeminiImageBackend()
    out = await backend.generate("Matte obsidian slate texture", tmp_path / "slab.webp")

    assert len(calls) == 2
    assert out.is_file()


def test_pregate_normalizes_seams_using_id_or_midpoint_without_crashing(tmp_path: Path) -> None:
    """Trial B regression: window.__seams entries using `id` instead of `name` must not crash pregate.mjs."""
    html = tmp_path / "study.html"
    html.write_text(
        """<!doctype html>
<html><head><meta charset="utf-8"><style>
body { margin: 0; background: #f5f1e8; color: #181c22; min-height: 240vh; }
.stage { position: fixed; inset: 0; padding: 40px; }
@media (prefers-reduced-motion: reduce) { .stage { position: static; } }
</style></head>
<body>
<div class="stage">
  <div id="art" style="width:160px;height:160px;background:#177370;border-radius:12px;"></div>
  <h1>The model is not the whole service - seam normalization check.</h1>
  <button type="button">Preview motion</button>
</div>
<script>
const art = document.getElementById('art');
window.__seams = [{ id: 'seam-03-to-04', start: 0.35, end: 0.65 }, { label: 'seam/mid', at: 0.75 }];
window.__seek = (u) => { art.style.transform = `translateX(${Math.round(u * 80)}px)`; };
window.__settle = () => {};
window.__textAt = () => [{ text: 'The model is not the whole service', x: 40, y: 220, width: 320, height: 32, kind: 'h1' }];
window.__ready = true;
</script></body></html>""",
        encoding="utf-8",
    )
    rep = lib.pregate(html, review_dir=tmp_path / "rev_seams", form="scroll")
    assert rep.ok is True
    assert len(rep.artifacts.transition_strips) == 2


def test_review_prompt_includes_vertical_slice_scope_notice_for_study_html(tmp_path: Path) -> None:
    """Trial A regression: study.html reviews must scope critiques to the vertical slice, not deferred full-essay beats."""
    from setpiece.capabilities.review.review import _build_review_prompt
    from setpiece.schemas import DeterminismCheck, PortraitCheck, PregateArtifacts, PregateReport

    study_rep = PregateReport(
        ok=True,
        html_path=str(tmp_path / "study.html"),
        form="scroll",
        bytes=1024,
        determinism=DeterminismCheck(
            passed=True, checkpoints_tested=3, worst_mean_diff=0.0, worst_max_diff=0.0, exact_hash_matches=3
        ),
        portrait=PortraitCheck(passed=True, frame_count=8, tile_aspect_ratio=0.4626, aspect_within_tolerance=True),
        artifacts=PregateArtifacts(review_dir=str(tmp_path)),
    )
    prompt = _build_review_prompt(study_rep, "# Treatment", "# Grounding\n\nmode: creative", [], [])
    assert "Gate 2 Production Study vertical slice" in prompt
    assert "deferred to `setpiece realize`" in prompt
