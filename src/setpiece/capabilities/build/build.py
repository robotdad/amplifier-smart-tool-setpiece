"""Deterministic single-file HTML bundler (`setpiece build`)."""

from pathlib import Path
import re
import shutil
import subprocess

from setpiece.capabilities.doctor.doctor import ESBUILD_CANDIDATES, locate_node_module
from setpiece.runtime.sheets import sha256_file
from setpiece.schemas import BuildReport, FormKind, SetpieceError

ADVISORY_CANVAS_BYTES = 8 * 1024 * 1024
# Detect runtime network URLs in script/src/href/url() while ignoring SVG/XML namespace URIs.
EXTERNAL_URL_RE = re.compile(
    r"""(?:src|href)\s*=\s*["'](https?://[^"']+)["']|url\(\s*["']?(https?://[^"')]+)["']?\s*\)""",
    re.IGNORECASE,
)
SAFE_NS_PREFIXES = (
    "http://www.w3.org/",
    "https://www.w3.org/",
)


def _runtime_script(name: str) -> Path:
    return Path(__file__).parents[2] / "runtime" / name


def _detect_form(project_dir: Path, explicit_form: FormKind | None) -> FormKind:
    if explicit_form is not None:
        return explicit_form
    assets_file = project_dir / "assets.json"
    if assets_file.is_file():
        text = assets_file.read_text(encoding="utf-8")
        if '"form": "scroll"' in text or '"form":"scroll"' in text:
            return "scroll"
        if '"form": "cinematic"' in text or '"form":"cinematic"' in text:
            return "cinematic"
    src_text = ""
    for candidate in (
        project_dir / "src" / "main.js",
        project_dir / "src" / "stage.js",
        project_dir / "src" / "deck.js",
    ):
        if candidate.is_file():
            src_text += candidate.read_text(encoding="utf-8", errors="ignore")
    return "cinematic" if "__film" in src_text else "scroll"


def _find_external_runtime_urls(html: str) -> list[str]:
    urls: list[str] = []
    for match in EXTERNAL_URL_RE.finditer(html):
        url = match.group(1) or match.group(2) or ""
        if not url or url.startswith(SAFE_NS_PREFIXES):
            continue
        # Allow ordinary outbound <a href="https://..."> source links; flag executable/media/stylesheet loads.
        start = max(0, match.start() - 24)
        snippet = html[start : match.start()].lower()
        if "<a " in snippet and "href=" in match.group(0).lower():
            continue
        urls.append(url)
    return sorted(set(urls))


def build(
    project_dir: Path,
    output_path: Path | None = None,
    form: FormKind | None = None,
    target_bytes: int | None = None,
) -> BuildReport:
    """Bundle a Setpiece project's modular `src/` into one offline self-contained HTML file."""
    resolved_dir = project_dir.resolve()
    if not resolved_dir.is_dir():
        raise SetpieceError(
            code="project-not-found",
            message=f"Project directory does not exist: {resolved_dir}.",
            remedy="Pass the path to an existing Setpiece project directory containing `src/` or `index.html`.",
        )

    node_bin = shutil.which("node")
    if not node_bin:
        raise SetpieceError(
            code="node-not-found",
            message="Node.js is required to bundle Setpiece projects, but `node` was not found on PATH.",
            remedy="Install Node.js 20+ (https://nodejs.org/) and re-run `setpiece doctor`.",
        )

    out_file = (output_path or (resolved_dir / f"{resolved_dir.name}.html")).resolve()
    resolved_form = _detect_form(resolved_dir, form)
    esbuild_path = locate_node_module("esbuild", "SETPIECE_ESBUILD_PATH", ESBUILD_CANDIDATES)

    # Support project-provided build.sh if no src/main.js exists or use Setpiece's built-in bundler.
    bundler = _runtime_script("bundle.mjs")
    cmd = [node_bin, str(bundler), str(resolved_dir), str(out_file)]
    if esbuild_path:
        cmd.append(esbuild_path)

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
    if proc.returncode != 0:
        raise SetpieceError(
            code="build-failed",
            message=f"Bundling failed for {resolved_dir}: {(proc.stderr or proc.stdout).strip()[:600]}",
            remedy="Inspect the bundler error above, ensure `esbuild` and project imports resolve, and run `setpiece build` again.",
        )

    if not out_file.is_file():
        raise SetpieceError(
            code="build-output-missing",
            message=f"Bundler exited 0 but did not produce {out_file}.",
            remedy="Check `src/` entry files and permissions on the output directory.",
        )

    html_text = out_file.read_text(encoding="utf-8", errors="replace")
    external_urls = _find_external_runtime_urls(html_text)
    if external_urls:
        raise SetpieceError(
            code="external-runtime-urls",
            message=f"Built HTML contains {len(external_urls)} external runtime URL(s): {', '.join(external_urls[:5])}",
            remedy="Inline all scripts, stylesheets, fonts, images, and audio so the deliverable runs with zero network requests.",
        )

    size_bytes = out_file.stat().st_size
    digest = sha256_file(out_file)
    advisories: list[str] = []
    if size_bytes > ADVISORY_CANVAS_BYTES:
        mb = size_bytes / (1024 * 1024)
        advisories.append(
            f"Bundle is {mb:.2f} MB (> 8 MB); some host Canvas attachment surfaces cap saved files around 8 MB."
        )
    exceeds_target = target_bytes is not None and size_bytes > target_bytes
    if exceeds_target and target_bytes is not None:
        advisories.append(f"Bundle size {size_bytes} bytes exceeds caller target of {target_bytes} bytes.")

    return BuildReport(
        ok=not exceeds_target,
        output_path=str(out_file),
        bytes=size_bytes,
        sha256=digest,
        form=resolved_form,
        external_urls=external_urls,
        advisories=advisories,
        target_bytes=target_bytes,
        exceeds_target=exceeds_target,
    )
