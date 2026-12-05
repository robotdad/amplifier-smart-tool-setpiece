"""Pluggable media-generation boundaries (`ImageBackend` and `NarrationBackend`) with caller-first precedence."""

import os
from pathlib import Path
from typing import Protocol

from setpiece.runtime.sheets import sha256_file
from setpiece.schemas import AssetManifest, SetpieceError, resolve_project_path


class ImageBackend(Protocol):
    """Generates raster visual plates when not already supplied/locked by the caller."""

    name: str

    async def generate(
        self,
        prompt: str,
        output_path: Path,
        width: int | None = None,
        height: int | None = None,
    ) -> Path: ...


class NarrationBackend(Protocol):
    """Synthesizes Cinematic narration audio clips when not already supplied/locked by the caller."""

    name: str

    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: str | None = None,
    ) -> Path: ...


def resolve_image_backend(backend: ImageBackend | None = None) -> ImageBackend | None:
    """Pick an injected ImageBackend, else auto-detect Gemini or OpenAI credentials if present."""
    if backend is not None:
        return backend
    from setpiece.media.backends import GeminiImageBackend, OpenAIImageBackend

    if os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"):
        return GeminiImageBackend()
    if os.environ.get("OPENAI_API_KEY"):
        return OpenAIImageBackend()
    return None


def resolve_narration_backend(backend: NarrationBackend | None = None) -> NarrationBackend | None:
    """Pick an injected NarrationBackend, else auto-detect OpenAI or Gemini credentials if present."""
    if backend is not None:
        return backend
    from setpiece.media.backends import GeminiNarrationBackend, OpenAINarrationBackend

    if os.environ.get("OPENAI_API_KEY"):
        return OpenAINarrationBackend()
    if os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"):
        return GeminiNarrationBackend()
    return None


async def fulfill_asset_slots(
    project_dir: Path,
    manifest: AssetManifest,
    slot_ids: set[str] | None = None,
    image_backend: ImageBackend | None = None,
    narration_backend: NarrationBackend | None = None,
    fail_on_missing: bool = False,
) -> list[str]:
    """Fulfill requested un-locked asset slots using caller files first, then pluggable backends.

    Returns the list of required slot IDs that remain unfilled. When `fail_on_missing=True` and any
    required slot remains unfilled, raises a loud `SetpieceError` naming both remedies.
    """
    resolved_img = resolve_image_backend(image_backend)
    resolved_tts = resolve_narration_backend(narration_backend)
    unfilled: list[str] = []

    for entry in manifest.assets:
        if slot_ids is not None and entry.id not in slot_ids:
            continue
        if entry.status == "missing_optional" or entry.production_path in (
            "builtin-shader",
            "builtin-math",
            "optional-gap",
        ):
            continue

        # Caller-supplied or locked files on disk ALWAYS win and are never overwritten.
        if entry.path is not None:
            existing = resolve_project_path(project_dir, entry.path)
            if existing.exists():
                if existing.is_file() and entry.sha256 is None:
                    entry.sha256 = sha256_file(existing)
                if entry.status == "planned":
                    entry.status = "supplied"
                continue

        if entry.locked:
            unfilled.append(entry.id)
            continue

        if entry.production_path == "generate-plate" or entry.kind in ("plate", "mesh_texture"):
            if resolved_img is None or not entry.prompt.strip():
                unfilled.append(entry.id)
                continue
            rel = entry.path or f"assets/plates/{entry.id}.webp"
            out = resolve_project_path(project_dir, rel)
            generated = await resolved_img.generate(
                prompt=entry.prompt,
                output_path=out,
                width=entry.spec.width,
                height=entry.spec.height,
            )
            entry.path = str(generated.relative_to(project_dir.resolve()))
            entry.sha256 = sha256_file(generated)
            entry.status = "generated"
            continue

        if entry.production_path == "generate-narration" or entry.kind == "narration_clip":
            if resolved_tts is None or not entry.prompt.strip():
                unfilled.append(entry.id)
                continue
            rel = entry.path or f"assets/narration/{entry.id}.mp3"
            out = resolve_project_path(project_dir, rel)
            generated = await resolved_tts.synthesize(text=entry.prompt, output_path=out)
            entry.path = str(generated.relative_to(project_dir.resolve()))
            entry.sha256 = sha256_file(generated)
            entry.status = "generated"
            continue

        if entry.production_path == "caller-supplied":
            unfilled.append(entry.id)

    (project_dir / "assets.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    if unfilled and fail_on_missing:
        manifest_file = (project_dir / "assets.json").resolve()
        raise SetpieceError(
            code="missing-required-assets",
            message=f"Required asset slot(s) are not available: {', '.join(unfilled)}.",
            remedy=(
                f"Either supply and lock those files in {manifest_file} (for example using your host's image/audio "
                "tools and `setpiece validate-assets`), OR configure a media backend credential "
                "(GOOGLE_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY) or custom ImageBackend/NarrationBackend."
            ),
        )

    return unfilled
