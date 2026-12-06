"""Deterministic GPU-Chromium pre-gate verification and multi-lens capture builder."""

import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

from setpiece.capabilities.doctor.doctor import PLAYWRIGHT_CANDIDATES, locate_node_module
from setpiece.core.progress import emit_progress
from setpiece.runtime.sheets import build_desktop_sheets, build_portrait_sheet, measure_frame, pair_pixel_diff
from setpiece.schemas import (
    AudioMetric,
    DeterminismCheck,
    FormKind,
    FrameMetric,
    PopEvent,
    PortraitCheck,
    PregateArtifacts,
    PregateReport,
    SetpieceError,
    StaticRunEvent,
    TextBox,
    TextCheckIssue,
    TextSnapshot,
)

ADVISORY_CANVAS_BYTES = 8 * 1024 * 1024
PORTRAIT_EXPECTED_RATIO = 390.0 / 844.0
QUOTED_RE = re.compile(r'"([^"]{12,240})"')


def _runtime_script(name: str) -> Path:
    return Path(__file__).parents[2] / "runtime" / name


def _boxes_overlap(a: TextBox, b: TextBox) -> bool:
    if a.width <= 0 or a.height <= 0 or b.width <= 0 or b.height <= 0:
        return False
    # Ignore parent/child containment where one element wraps the other.
    if a.text in b.text or b.text in a.text:
        return False
    ax2, ay2 = a.x + a.width, a.y + a.height
    bx2, by2 = b.x + b.width, b.y + b.height
    overlap_w = min(ax2, bx2) - max(a.x, b.x)
    overlap_h = min(ay2, by2) - max(a.y, b.y)
    return overlap_w > 6 and overlap_h > 6


def _analyze_text_snapshots(
    snapshots: list[TextSnapshot],
    fact_sheet_path: Path | None,
) -> list[TextCheckIssue]:
    issues: list[TextCheckIssue] = []
    fact_text = ""
    if fact_sheet_path is not None and fact_sheet_path.is_file():
        raw_fact = fact_sheet_path.read_text(encoding="utf-8", errors="replace")
        # Creative mode projects skip factual quote verification.
        if "mode: creative" not in raw_fact.lower():
            fact_text = re.sub(r"\s+", " ", raw_fact).lower()

    checked_quotes: set[str] = set()
    for snap in snapshots:
        for i, first in enumerate(snap.items):
            for second in snap.items[i + 1 :]:
                if _boxes_overlap(first, second):
                    issues.append(
                        TextCheckIssue(
                            severity="warning",
                            code="text-overlap",
                            coord=snap.coord,
                            message=f"Overlapping text boxes at coord {snap.coord}: {first.text[:40]!r} vs {second.text[:40]!r}.",
                        )
                    )
            if fact_text:
                for quote in QUOTED_RE.findall(first.text):
                    norm = re.sub(r"\s+", " ", quote).strip().lower()
                    if norm and norm not in checked_quotes:
                        checked_quotes.add(norm)
                        if norm not in fact_text:
                            issues.append(
                                TextCheckIssue(
                                    severity="error",
                                    code="unverified-quote",
                                    coord=snap.coord,
                                    message=f'Quoted text "{quote[:80]}" at coord {snap.coord} was not found verbatim in fact-sheet.md.',
                                )
                            )
    return issues


def _analyze_motion_frames(
    motion_frames: list[dict[str, Any]],
    form: FormKind,
) -> tuple[list[PopEvent], list[StaticRunEvent]]:
    pops: list[PopEvent] = []
    static_runs: list[StaticRunEvent] = []
    diffs: list[tuple[dict[str, Any], dict[str, Any], float]] = []

    for idx in range(len(motion_frames) - 1):
        fa = motion_frames[idx]
        fb = motion_frames[idx + 1]
        mean_d, _, _ = pair_pixel_diff(Path(fa["path"]), Path(fb["path"]))
        diffs.append((fa, fb, mean_d))

    if diffs:
        median = sorted(d for _, _, d in diffs)[len(diffs) // 2]
        pop_threshold = max(38.0, median * 4.5)
        for fa, fb, d in diffs:
            if d >= pop_threshold:
                pops.append(
                    PopEvent(
                        from_label=str(fa["label"]),
                        to_label=str(fb["label"]),
                        from_coord=float(fa["coord"]),
                        to_coord=float(fb["coord"]),
                        mean_diff=d,
                    )
                )

    # Flag long unintended static runs only on cinematic motion timelines (scroll allows reading holds).
    if form == "cinematic":
        run_start: float | None = None
        run_count = 0
        last_coord = 0.0
        for fa, fb, d in diffs:
            if d < 0.25:
                if run_start is None:
                    run_start = float(fa["coord"])
                    run_count = 2
                else:
                    run_count += 1
                last_coord = float(fb["coord"])
            else:
                if run_start is not None and run_count >= 5:
                    static_runs.append(
                        StaticRunEvent(start_coord=run_start, end_coord=last_coord, frame_count=run_count)
                    )
                run_start = None
                run_count = 0
        if run_start is not None and run_count >= 5:
            static_runs.append(StaticRunEvent(start_coord=run_start, end_coord=last_coord, frame_count=run_count))

    return pops, static_runs


def pregate(
    html_path: Path,
    review_dir: Path | None = None,
    form: FormKind | None = None,
    fact_sheet: Path | None = None,
    target_bytes: int | None = None,
) -> PregateReport:
    """Run deterministic GPU-Chromium pre-gate checks and build multi-lens visual contact sheets."""
    resolved_html = html_path.resolve()
    if not resolved_html.is_file():
        raise SetpieceError(
            code="html-not-found",
            message=f"Deliverable HTML does not exist: {resolved_html}.",
            remedy="Run `setpiece build` first or pass the path to an existing standalone HTML file.",
        )

    node_bin = shutil.which("node")
    if not node_bin:
        raise SetpieceError(
            code="node-not-found",
            message="Node.js is required for `setpiece pregate`, but `node` was not found on PATH.",
            remedy="Install Node.js 20+ and re-run `setpiece doctor`.",
        )

    pw_path = locate_node_module("playwright", "SETPIECE_PLAYWRIGHT_PATH", PLAYWRIGHT_CANDIDATES)
    if not pw_path:
        raise SetpieceError(
            code="playwright-not-found",
            message="Playwright with Chromium is required for `setpiece pregate`.",
            remedy="Install Playwright (`npm install -g playwright && npx playwright install chromium`) or set SETPIECE_PLAYWRIGHT_PATH.",
        )

    out_dir = (review_dir or (resolved_html.parent / "review")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    harness = _runtime_script("pregate.mjs")
    opts = {"form": form or "auto", "playwrightPath": pw_path}
    emit_progress("pregate", f"capturing {resolved_html.name} in GPU-Chromium")

    proc = subprocess.run(
        [node_bin, str(harness), str(resolved_html), str(out_dir), json.dumps(opts)],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    if proc.returncode != 0:
        raise SetpieceError(
            code="pregate-capture-failed",
            message=f"GPU-Chromium capture failed for {resolved_html}: {(proc.stderr or proc.stdout).strip()[:600]}",
            remedy="Run `setpiece doctor`, verify Chromium launches on this host, and fix any startup crash in the HTML.",
        )

    raw_path = out_dir / "raw-capture.json"
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    resolved_form: FormKind = "cinematic" if raw.get("form") == "cinematic" else "scroll"

    # Measure luminance & variance across desktop frames
    desktop_raw: list[dict[str, Any]] = raw.get("desktopFrames", [])
    metrics: list[FrameMetric] = [
        measure_frame(str(f["label"]), float(f["coord"]), Path(f["path"])) for f in desktop_raw
    ]

    # Build multi-lens contact sheets
    desktop_sheets = build_desktop_sheets(
        [(str(f["label"]), Path(f["path"])) for f in desktop_raw],
        out_dir,
        prefix="desktop",
        cols=4,
        rows_per_sheet=5,
    )
    notext_raw: list[dict[str, Any]] = raw.get("notextFrames", [])
    notext_sheets = build_desktop_sheets(
        [(str(f["label"]), Path(f["path"])) for f in notext_raw],
        out_dir,
        prefix="notext",
        cols=4,
        rows_per_sheet=3,
    )

    transition_strips: list[str] = []
    for group in raw.get("stripGroups", []):
        gname = str(group["name"])
        gframes = [(str(f["label"]), Path(f["path"])) for f in group.get("frames", [])]
        transition_strips.extend(
            build_desktop_sheets(gframes, out_dir, prefix=f"strip-{gname}", cols=4, rows_per_sheet=2)
        )

    portrait_raw: list[dict[str, Any]] = raw.get("portraitFrames", [])
    portrait_sheet_path: str | None = None
    tile_ratio: float | None = None
    if portrait_raw:
        portrait_sheet_path, tile_ratio = build_portrait_sheet(
            [(str(f["label"]), Path(f["path"])) for f in portrait_raw],
            out_dir / "portrait-390x844.jpg",
        )
    aspect_ok = tile_ratio is None or abs(tile_ratio - PORTRAIT_EXPECTED_RATIO) / PORTRAIT_EXPECTED_RATIO <= 0.01

    # Reverse determinism pixel comparison
    det_pairs: list[dict[str, Any]] = raw.get("detPairs", [])
    worst_mean = 0.0
    worst_max = 0.0
    exact_matches = 0
    for pair in det_pairs:
        mean_d, max_d, exact = pair_pixel_diff(Path(pair["a"]), Path(pair["b"]))
        worst_mean = max(worst_mean, mean_d)
        worst_max = max(worst_max, max_d)
        if exact:
            exact_matches += 1
    det_passed = worst_mean <= 2.0

    # Motion pop & static-run scan
    pops, static_runs = _analyze_motion_frames(raw.get("motionFrames", []), resolved_form)

    # Text hook checks (overlaps + fact-sheet quote check when present)
    text_snaps = [
        TextSnapshot(
            coord=float(s["coord"]),
            items=[TextBox.model_validate(item) for item in s.get("items", [])],
        )
        for s in raw.get("textSnapshots", [])
    ]
    resolved_fact = fact_sheet or (resolved_html.parent / "fact-sheet.md")
    text_issues = _analyze_text_snapshots(text_snaps, resolved_fact if resolved_fact.is_file() else None)

    audio_raw = raw.get("audioProbe", {})
    audio_metric = AudioMetric(
        measured=bool(audio_raw.get("measured", False)),
        peak=audio_raw.get("peak"),
        rms_db=audio_raw.get("rms_db"),
        clipping=bool(audio_raw.get("clipping", False)),
        silences=audio_raw.get("silences", []),
        narration_decoded=audio_raw.get("narration_decoded"),
        narration_overlap_detected=bool(audio_raw.get("narration_overlap_detected", False)),
        note=str(audio_raw.get("note", "")),
    )

    page_errors: list[str] = list(raw.get("pageErrors", []))
    console_errors: list[str] = list(raw.get("consoleErrors", []))
    webgl_errors: list[str] = list(raw.get("webglErrors", []))
    external_requests: list[str] = list(raw.get("externalRequests", []))

    size_bytes = resolved_html.stat().st_size
    advisories: list[str] = []
    if size_bytes > ADVISORY_CANVAS_BYTES:
        advisories.append(
            f"Deliverable is {size_bytes / (1024 * 1024):.2f} MB (> 8 MB); some host Canvas attachment surfaces cap saved files around 8 MB."
        )
    if target_bytes is not None and size_bytes > target_bytes:
        advisories.append(f"Deliverable size {size_bytes} bytes exceeds caller target of {target_bytes} bytes.")
    if pops:
        advisories.append(f"Fine-step motion scan flagged {len(pops)} sudden frame-difference spike(s).")
    if static_runs:
        advisories.append(f"Motion scan flagged {len(static_runs)} static run(s) of 5+ near-identical frames.")

    failures: list[str] = []
    if page_errors:
        failures.append(f"{len(page_errors)} page error(s) observed during capture.")
    if console_errors:
        failures.append(f"{len(console_errors)} console error(s) observed during capture.")
    if webgl_errors:
        failures.append(f"{len(webgl_errors)} WebGL shader/compile error(s) observed.")
    if external_requests:
        failures.append(f"{len(external_requests)} external runtime network request(s) attempted.")
    black_frames = [m.label for m in metrics if m.black_frame]
    if len(black_frames) > 2:
        failures.append(f"{len(black_frames)} unintended black frame(s) detected: {', '.join(black_frames[:5])}.")
    if not det_passed:
        failures.append(f"Reverse/out-of-order seek determinism failed (worst mean diff {worst_mean}/255 > 2.0).")
    if not aspect_ok:
        failures.append(f"Portrait contact-sheet tile aspect ratio {tile_ratio} drifted >1% from 390/844.")
    if audio_metric.clipping:
        failures.append(f"Offline audio render clipped (peak={audio_metric.peak}).")
    if audio_metric.narration_overlap_detected:
        failures.append("Rapid stepping produced overlapping narration tracks.")
    quote_errors = [i for i in text_issues if i.severity == "error"]
    if quote_errors:
        failures.append(f"{len(quote_errors)} quoted line(s) did not match fact-sheet.md verbatim.")
    controls_raw = dict(raw.get("controlsChecked", {}))
    rm_metrics = dict(raw.get("reducedMotionMetrics", {}))
    if resolved_form == "scroll":
        if raw.get("reducedMotionOk") is False:
            sh = rm_metrics.get("scrollHeight")
            vh = rm_metrics.get("innerHeight")
            dim_note = f" (scrollHeight={sh}px vs viewport={vh}px)" if sh is not None and vh is not None else ""
            failures.append(
                f"Scroll prefers-reduced-motion: reduce collapsed to a static single-viewport box{dim_note} or lacked readable text; "
                "render a full scrollable stacked reading edition and offer a quiet 'Preview motion' toggle."
            )
        if not controls_raw.get("reduced_motion_toggle", False):
            advisories.append(
                "No 'Preview motion' toggle detected under prefers-reduced-motion: reduce; add one so viewers with OS reduced motion enabled can inspect transitions on demand."
            )

    report = PregateReport(
        ok=len(failures) == 0,
        html_path=str(resolved_html),
        form=resolved_form,
        bytes=size_bytes,
        page_errors=page_errors,
        console_errors=console_errors,
        webgl_errors=webgl_errors,
        external_requests=external_requests,
        controls_checked=dict(raw.get("controlsChecked", {})),
        reduced_motion_ok=raw.get("reducedMotionOk"),
        determinism=DeterminismCheck(
            passed=det_passed,
            checkpoints_tested=len(det_pairs),
            worst_mean_diff=worst_mean,
            worst_max_diff=worst_max,
            exact_hash_matches=exact_matches,
        ),
        portrait=PortraitCheck(
            passed=bool(portrait_raw) and aspect_ok,
            frame_count=len(portrait_raw),
            sheet_path=portrait_sheet_path,
            tile_aspect_ratio=tile_ratio,
            aspect_within_tolerance=aspect_ok,
        ),
        audio=audio_metric,
        frame_metrics=metrics,
        pop_events=pops,
        static_runs=static_runs,
        text_issues=text_issues,
        advisories=advisories,
        failures=failures,
        artifacts=PregateArtifacts(
            review_dir=str(out_dir),
            desktop_sheets=desktop_sheets,
            transition_strips=transition_strips,
            notext_sheets=notext_sheets,
            portrait_sheet=portrait_sheet_path,
            ui_snapshots=dict(raw.get("uiSnapshots", {})),
        ),
    )

    (out_dir / "pregate-report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return report
