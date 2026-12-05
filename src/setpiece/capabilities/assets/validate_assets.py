"""Deterministic validation of a project's `assets.json` manifest and files on disk."""

import json
from pathlib import Path

from PIL import Image
from pydantic import ValidationError

from setpiece.runtime.sheets import sha256_file
from setpiece.schemas import (
    AssetManifest,
    AssetValidationIssue,
    AssetValidationReport,
    SetpieceError,
    resolve_project_path,
)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".m4a", ".webm"}


def load_asset_manifest(project_or_manifest: Path) -> tuple[Path, Path, AssetManifest]:
    """Load and parse `assets.json` from a project directory or explicit manifest path."""
    target = project_or_manifest.resolve()
    if target.is_dir():
        manifest_path = target / "assets.json"
        project_dir = target
    else:
        manifest_path = target
        project_dir = target.parent

    if not manifest_path.is_file():
        raise SetpieceError(
            code="asset-manifest-not-found",
            message=f"No assets.json manifest found at {manifest_path}.",
            remedy="Run `setpiece plan` to create a project manifest or pass the path to an existing `assets.json`.",
        )

    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest = AssetManifest.model_validate(raw)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        raise SetpieceError(
            code="asset-manifest-invalid",
            message=f"Could not parse {manifest_path}: {exc}",
            remedy="Fix the JSON syntax or schema fields in `assets.json` and run `setpiece validate-assets` again.",
        ) from None

    return project_dir, manifest_path, manifest


def _check_image(
    asset_id: str, file_path: Path, expected_w: int | None, expected_h: int | None
) -> list[AssetValidationIssue]:
    issues: list[AssetValidationIssue] = []
    if file_path.suffix.lower() not in IMAGE_EXTS:
        issues.append(
            AssetValidationIssue(
                asset_id=asset_id,
                severity="error",
                code="invalid-image-format",
                message=f"{file_path.name} has unsupported image extension {file_path.suffix!r}.",
                remedy=f"Provide an image ending in one of: {', '.join(sorted(IMAGE_EXTS))}.",
            )
        )
        return issues
    try:
        with Image.open(file_path) as img:
            width, height = img.size
    except OSError as exc:
        issues.append(
            AssetValidationIssue(
                asset_id=asset_id,
                severity="error",
                code="corrupt-image",
                message=f"{file_path} could not be decoded as an image: {exc}",
                remedy="Replace the corrupt image file and re-run `setpiece validate-assets`.",
            )
        )
        return issues

    if expected_w is not None and width < int(expected_w * 0.5):
        issues.append(
            AssetValidationIssue(
                asset_id=asset_id,
                severity="warning",
                code="image-low-resolution",
                message=f"{file_path.name} is {width}x{height}, much smaller than requested width {expected_w}.",
                remedy="Supply a higher-resolution plate or update `spec.width` in `assets.json`.",
            )
        )
    if expected_h is not None and height < int(expected_h * 0.5):
        issues.append(
            AssetValidationIssue(
                asset_id=asset_id,
                severity="warning",
                code="image-low-height",
                message=f"{file_path.name} is {width}x{height}, much shorter than requested height {expected_h}.",
                remedy="Supply a taller plate or update `spec.height` in `assets.json`.",
            )
        )
    return issues


def validate_assets(project_or_manifest: Path, require_complete: bool = False) -> AssetValidationReport:
    """Deterministically validate a project's `assets.json`, hashes, files, anchors, and image integrity."""
    project_dir, manifest_path, manifest = load_asset_manifest(project_or_manifest)
    issues: list[AssetValidationIssue] = []
    missing_required: list[str] = []
    locked_count = 0
    verified_count = 0

    seen_ids: set[str] = set()
    for entry in manifest.assets:
        if entry.id in seen_ids:
            issues.append(
                AssetValidationIssue(
                    asset_id=entry.id,
                    severity="error",
                    code="duplicate-asset-id",
                    message=f"Duplicate asset id {entry.id!r} in assets.json.",
                    remedy="Ensure every slot in `assets.json` has a unique kebab-case `id`.",
                )
            )
        seen_ids.add(entry.id)

        if entry.locked:
            locked_count += 1

        for anchor_name, (ax, ay) in entry.anchors.items():
            if not (0.0 <= ax <= 1.0 and 0.0 <= ay <= 1.0):
                issues.append(
                    AssetValidationIssue(
                        asset_id=entry.id,
                        severity="error",
                        code="anchor-out-of-bounds",
                        message=f"Anchor {anchor_name!r} has coordinates ({ax}, {ay}) outside [0, 1].",
                        remedy="Normalize anchor coordinates to [0.0, 1.0] in plate space.",
                    )
                )

        needs_file = entry.production_path in ("generate-plate", "generate-narration", "caller-supplied")
        if entry.path is None:
            if entry.locked or (require_complete and needs_file and entry.status != "missing_optional"):
                missing_required.append(entry.id)
                issues.append(
                    AssetValidationIssue(
                        asset_id=entry.id,
                        severity="error",
                        code="missing-asset-file",
                        message=f"Slot {entry.id!r} ({entry.kind}) has no file path assigned.",
                        remedy=f"Populate `path` for {entry.id!r} in `assets.json` or generate it before realization.",
                    )
                )
            continue

        resolved = resolve_project_path(project_dir, entry.path)
        if not resolved.exists():
            missing_required.append(entry.id)
            issues.append(
                AssetValidationIssue(
                    asset_id=entry.id,
                    severity="error",
                    code="asset-file-not-found",
                    message=f"Slot {entry.id!r} points to missing path {resolved}.",
                    remedy=f"Place the file at {resolved} or update `path` in `assets.json`.",
                )
            )
            continue

        if entry.kind == "frame_sequence" and resolved.is_dir():
            frames = [p for p in sorted(resolved.iterdir()) if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
            if not frames:
                issues.append(
                    AssetValidationIssue(
                        asset_id=entry.id,
                        severity="error",
                        code="empty-frame-sequence",
                        message=f"Frame sequence directory {resolved} contains no image frames.",
                        remedy="Extract WebP/PNG/JPEG frames into the directory (e.g. via ffmpeg).",
                    )
                )
            else:
                verified_count += 1
            continue

        if not resolved.is_file():
            issues.append(
                AssetValidationIssue(
                    asset_id=entry.id,
                    severity="error",
                    code="asset-not-a-file",
                    message=f"Slot {entry.id!r} path {resolved} is a directory, expected a file.",
                    remedy="Point `path` to the asset file itself.",
                )
            )
            continue

        actual_hash = sha256_file(resolved)
        if entry.sha256 is not None and entry.sha256.lower() != actual_hash:
            issues.append(
                AssetValidationIssue(
                    asset_id=entry.id,
                    severity="error",
                    code="asset-sha256-mismatch",
                    message=f"Slot {entry.id!r} SHA-256 mismatch: expected {entry.sha256}, found {actual_hash}.",
                    remedy="Update `sha256` in `assets.json` if the replacement was intentional, or restore the original file.",
                )
            )
            continue

        if entry.kind in ("plate", "mesh_texture"):
            img_issues = _check_image(entry.id, resolved, entry.spec.width, entry.spec.height)
            issues.extend(img_issues)
            if any(i.severity == "error" for i in img_issues):
                continue
        elif entry.kind in ("audio_clip", "narration_clip") and resolved.suffix.lower() not in AUDIO_EXTS:
            issues.append(
                AssetValidationIssue(
                    asset_id=entry.id,
                    severity="error",
                    code="invalid-audio-format",
                    message=f"{resolved.name} has unsupported audio extension {resolved.suffix!r}.",
                    remedy=f"Provide an audio file ending in one of: {', '.join(sorted(AUDIO_EXTS))}.",
                )
            )
            continue

        verified_count += 1

    has_errors = any(issue.severity == "error" for issue in issues)
    return AssetValidationReport(
        ok=not has_errors,
        manifest_path=str(manifest_path),
        total_assets=len(manifest.assets),
        locked_assets=locked_count,
        verified_assets=verified_count,
        missing_required=missing_required,
        issues=issues,
    )
