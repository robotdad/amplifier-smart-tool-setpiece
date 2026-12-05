"""Tests for Setpiece's deterministic core: doctor, validate-assets, build, and pregate."""

import json
from pathlib import Path

from PIL import Image
import pytest
from typer.testing import CliRunner

from setpiece import lib
from setpiece.cli import app
from setpiece.runtime.sheets import sha256_file
from setpiece.schemas import AssetEntry, AssetManifest, AssetSpec, SetpieceError

runner = CliRunner()


def _write_png(path: Path, width: int = 320, height: int = 200, color: tuple[int, int, int] = (40, 80, 120)) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (width, height), color)
    img.save(path, format="PNG")
    return sha256_file(path)


def test_doctor_runs_without_model_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    report = lib.doctor()
    names = {check.name for check in report.checks}

    assert {"node", "esbuild", "playwright", "pillow", "ffmpeg", "amplifier-agent"} <= names
    assert report.ok is True

    cli_res = runner.invoke(app, ["doctor", "--json"])
    assert cli_res.exit_code == 0
    assert json.loads(cli_res.stdout)["ok"] is True


def test_validate_assets_checks_hashes_anchors_missing_and_corrupt_files(tmp_path: Path) -> None:
    plate_path = tmp_path / "plates" / "hero.png"
    digest = _write_png(plate_path, 1600, 1000)

    manifest = AssetManifest(
        project="demo",
        form="scroll",
        grounding="factual",
        assets=[
            AssetEntry(
                id="plate-01-hero",
                kind="plate",
                role="Opening scene",
                production_path="caller-supplied",
                motion_mode="plate_shader",
                spec=AssetSpec(width=1600, height=1000, negative_space_zone="left"),
                status="supplied",
                locked=True,
                path="plates/hero.png",
                sha256=digest,
                anchors={"focus": (0.65, 0.42)},
            )
        ],
    )
    (tmp_path / "assets.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    ok_report = lib.validate_assets(tmp_path, require_complete=True)
    assert ok_report.ok is True
    assert ok_report.locked_assets == 1
    assert ok_report.verified_assets == 1

    # Tamper with file -> SHA-256 mismatch caught deterministically
    _write_png(plate_path, 1600, 1000, color=(200, 30, 30))
    bad_hash = lib.validate_assets(tmp_path)
    assert bad_hash.ok is False
    assert any(issue.code == "asset-sha256-mismatch" for issue in bad_hash.issues)

    # Out-of-bounds anchor caught deterministically
    manifest.assets[0].sha256 = sha256_file(plate_path)
    manifest.assets[0].anchors["bad"] = (1.5, 0.2)
    (tmp_path / "assets.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    bad_anchor = lib.validate_assets(tmp_path)
    assert bad_anchor.ok is False
    assert any(issue.code == "anchor-out-of-bounds" for issue in bad_anchor.issues)


def test_build_bundles_modular_src_and_blocks_external_runtime_urls(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "styles.css").write_text("body { margin: 0; background: #141820; color: #f5f2ea; }", encoding="utf-8")
    (src / "helper.js").write_text(
        "export function label(u) { return 'Pos ' + Math.round(u * 100); }", encoding="utf-8"
    )
    (src / "main.js").write_text(
        """
import { label } from './helper.js';
const root = document.getElementById('app');
const h = document.createElement('h1');
h.textContent = label(0);
root.appendChild(h);
window.__seek = (u) => { h.textContent = label(u); };
window.__settle = () => {};
window.__ready = true;
""",
        encoding="utf-8",
    )

    report = lib.build(tmp_path, form="scroll")
    assert report.ok is True
    assert Path(report.output_path).is_file()
    assert report.external_urls == []

    # Inject external runtime script -> must fail loud
    (src / "template.html").write_text(
        '<!doctype html><html><head><script src="https://cdn.example.invalid/bad.js"></script></head><body><div id="app"></div></body></html>',
        encoding="utf-8",
    )
    with pytest.raises(SetpieceError) as exc:
        lib.build(tmp_path, form="scroll")
    assert exc.value.code == "external-runtime-urls"


def test_pregate_verifies_scroll_html_portrait_aspect_and_catches_bad_quotes_and_errors(tmp_path: Path) -> None:
    html = tmp_path / "demo.html"
    html.write_text(
        """<!doctype html>
<html><head><meta charset="utf-8"><style>
body { margin: 0; font-family: sans-serif; background: linear-gradient(135deg, #1b2a4a, #c79a4b); color: #fff; min-height: 240vh; }
.stage { position: fixed; inset: 0; display: flex; flex-direction: column; justify-content: center; padding: 8vw; }
.notext .overlay { display: none; }
@media (prefers-reduced-motion: reduce) { .stage { position: static; } }
</style></head>
<body>
<div class="stage">
  <div id="art" style="width: 180px; height: 180px; border-radius: 50%; background: radial-gradient(circle, #f6d58e, #243b55);"></div>
  <h1 id="hl" class="overlay">Opening Title</h1>
  <p id="qt" class="overlay">"Exact verified quote from record."</p>
</div>
<script>
const params = new URLSearchParams(location.search);
if (params.get('notext') === '1') document.body.classList.add('notext');
const hl = document.getElementById('hl');
const art = document.getElementById('art');
window.__seek = (u) => {
  hl.textContent = u < 0.5 ? 'Opening Title' : 'Closing Movement';
  art.style.transform = `translateX(${Math.round(u * 120)}px) scale(${(1 + u * 0.4).toFixed(2)})`;
};
window.__settle = () => {};
window.__textAt = (u) => [{ text: hl.textContent, x: 40, y: 100, width: 280, height: 40, kind: 'h1' }, { text: document.getElementById('qt').textContent, x: 40, y: 160, width: 320, height: 30, kind: 'p' }];
window.__ready = true;
</script></body></html>""",
        encoding="utf-8",
    )
    fact = tmp_path / "fact-sheet.md"
    fact.write_text('# Fact Sheet\n\nVerified quote: "Exact verified quote from record."\n', encoding="utf-8")

    ok_rep = lib.pregate(html, review_dir=tmp_path / "rev_ok", form="scroll", fact_sheet=fact)
    assert ok_rep.ok is True
    assert ok_rep.determinism.passed is True
    assert ok_rep.determinism.exact_hash_matches == 3
    assert ok_rep.reduced_motion_ok is True
    assert ok_rep.portrait.passed is True
    assert ok_rep.portrait.aspect_within_tolerance is True
    assert ok_rep.artifacts.desktop_sheets
    assert ok_rep.artifacts.notext_sheets
    assert ok_rep.artifacts.portrait_sheet is not None

    # Mismatched quote in factual mode -> fails deterministically
    wrong_fact = tmp_path / "wrong-fact.md"
    wrong_fact.write_text("# Fact Sheet\n\nCompletely different content.\n", encoding="utf-8")
    bad_quote = lib.pregate(html, review_dir=tmp_path / "rev_badq", form="scroll", fact_sheet=wrong_fact)
    assert bad_quote.ok is False
    assert any(issue.code == "unverified-quote" for issue in bad_quote.text_issues)

    # Creative mode bypasses factual quote check cleanly
    creative_fact = tmp_path / "creative.md"
    creative_fact.write_text("# Grounding\n\nmode: creative\n", encoding="utf-8")
    creative_rep = lib.pregate(html, review_dir=tmp_path / "rev_creative", form="scroll", fact_sheet=creative_fact)
    assert creative_rep.ok is True
