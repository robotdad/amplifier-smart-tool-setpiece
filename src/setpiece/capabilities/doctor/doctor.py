"""Deterministic environment prerequisite checker for Setpiece."""

from importlib.util import find_spec
import os
from pathlib import Path
import shutil
import subprocess

from setpiece.schemas import DoctorReport, ToolCheck

PLAYWRIGHT_CANDIDATES = (
    "/home/robotdad/.local/lib/node_modules/playwright",
    "/usr/local/lib/node_modules/playwright",
)
ESBUILD_CANDIDATES = (
    "/home/robotdad/Work/smart-tools/.work/cinematic-take2/vendor/node_modules/esbuild",
    "/home/robotdad/.local/lib/node_modules/esbuild",
    "/usr/local/lib/node_modules/esbuild",
)


def _run_version(cmd: list[str]) -> str | None:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    line = (proc.stdout or proc.stderr).strip().splitlines()
    return line[0].strip() if line else "installed"


def locate_node_module(name: str, env_var: str, extra_candidates: tuple[str, ...]) -> str | None:
    """Find a Node module path from an override env var, known locations, or Node resolution."""
    override = os.environ.get(env_var)
    if override and Path(override).exists():
        return str(Path(override).resolve())
    for candidate in extra_candidates:
        if Path(candidate).exists():
            return str(Path(candidate).resolve())
    node_bin = shutil.which("node")
    if not node_bin:
        return None
    probe = subprocess.run(
        [node_bin, "-e", f"console.log(require.resolve('{name}'))"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if probe.returncode == 0 and probe.stdout.strip():
        return probe.stdout.strip()
    return None


def doctor() -> DoctorReport:
    """Inspect local deterministic prerequisites and report actionable install remedies."""
    checks: list[ToolCheck] = []

    node_path = shutil.which("node")
    node_ver = _run_version([node_path, "--version"]) if node_path else None
    checks.append(
        ToolCheck(
            name="node",
            required=True,
            available=bool(node_path and node_ver),
            version=node_ver,
            path=node_path,
            purpose="Runs the esbuild bundler and Playwright GPU-Chromium pre-gate.",
            remedy=None if node_path else "Install Node.js 20+ (https://nodejs.org/) and ensure `node` is on PATH.",
        )
    )

    esbuild_path = locate_node_module("esbuild", "SETPIECE_ESBUILD_PATH", ESBUILD_CANDIDATES)
    esbuild_bin = shutil.which("esbuild")
    esbuild_avail = bool(esbuild_path or esbuild_bin)
    checks.append(
        ToolCheck(
            name="esbuild",
            required=True,
            available=esbuild_avail,
            path=esbuild_path or esbuild_bin,
            purpose="Bundles modular src/ projects into single-file offline HTML deliverables.",
            remedy=None
            if esbuild_avail
            else "Install esbuild (`npm install -g esbuild` or into project `node_modules`) or set SETPIECE_ESBUILD_PATH.",
        )
    )

    pw_path = locate_node_module("playwright", "SETPIECE_PLAYWRIGHT_PATH", PLAYWRIGHT_CANDIDATES)
    checks.append(
        ToolCheck(
            name="playwright",
            required=True,
            available=bool(pw_path),
            path=pw_path,
            purpose="Drives GPU-enabled headless Chromium for `setpiece pregate` captures and smoke tests.",
            remedy=None
            if pw_path
            else "Install Playwright (`npm install -g playwright && npx playwright install chromium`) or set SETPIECE_PLAYWRIGHT_PATH.",
        )
    )

    pillow_ok = find_spec("PIL") is not None
    checks.append(
        ToolCheck(
            name="pillow",
            required=True,
            available=pillow_ok,
            purpose="Computes luminance, variance, frame-diff, reverse determinism, and contact sheets.",
            remedy=None if pillow_ok else "Reinstall setpiece (`uv sync`) so Pillow is present in the environment.",
        )
    )

    ffmpeg_path = shutil.which("ffmpeg")
    ffmpeg_ver = _run_version([ffmpeg_path, "-version"]) if ffmpeg_path else None
    checks.append(
        ToolCheck(
            name="ffmpeg",
            required=False,
            available=bool(ffmpeg_path),
            version=ffmpeg_ver,
            path=ffmpeg_path,
            purpose="Extracts scrubbable WebP frame sequences from supplied video clips and converts audio.",
            remedy=None if ffmpeg_path else "Install ffmpeg (`apt install ffmpeg` or `brew install ffmpeg`).",
        )
    )

    agent_ok = find_spec("amplifier_agent") is not None
    checks.append(
        ToolCheck(
            name="amplifier-agent",
            required=False,
            available=agent_ok,
            purpose="Optional model-backed runtime for `plan`, `realize`, `review`, and `revise`.",
            remedy=None if agent_ok else "Install with `setpiece[amplifier-agent]` to enable model-backed commands.",
        )
    )

    ok = all(check.available for check in checks if check.required)
    return DoctorReport(ok=ok, checks=checks)
