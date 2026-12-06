"""Deterministic image metrics and contact-sheet builders (Pillow, zero LLM calls)."""

import hashlib
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

from setpiece.schemas import FrameMetric

PORTRAIT_TILE_W = 260
PORTRAIT_TILE_H = 562  # Matches 390/844 = 0.4621 within <0.2%
DESKTOP_TILE_W = 480
DESKTOP_TILE_H = 270


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 of a file using streaming chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def measure_frame(label: str, coord: float, image_path: Path) -> FrameMetric:
    """Measure luminance floor, whiteout, and low-information variance on one captured frame."""
    with Image.open(image_path) as img:
        gray = img.convert("L")
        stat = ImageStat.Stat(gray)
        mean_l = float(stat.mean[0])
        std_l = float(stat.stddev[0])
        lo, hi = stat.extrema[0]
        min_l = float(lo)
        max_l = float(hi)
    return FrameMetric(
        label=label,
        coord=coord,
        mean_luminance=round(mean_l, 2),
        min_luminance=round(min_l, 2),
        max_luminance=round(max_l, 2),
        std_luminance=round(std_l, 2),
        low_info=std_l < 6.0 and 5.0 < mean_l < 250.0,
        black_frame=mean_l < 4.5 and std_l < 4.0,
        whiteout_frame=mean_l > 251.5 and std_l < 3.0,
    )


def pair_pixel_diff(path_a: Path, path_b: Path) -> tuple[float, float, bool]:
    """Return (mean_abs_diff, max_abs_diff, sha256_equal) between two PNG/JPEG frames."""
    same_hash = sha256_file(path_a) == sha256_file(path_b)
    if same_hash:
        return 0.0, 0.0, True
    with Image.open(path_a) as img_a, Image.open(path_b) as img_b:
        rgb_a = img_a.convert("RGB")
        rgb_b = img_b.convert("RGB")
        if rgb_a.size != rgb_b.size:
            rgb_b = rgb_b.resize(rgb_a.size, Image.Resampling.LANCZOS)
        diff = ImageChops.difference(rgb_a, rgb_b)
        stat = ImageStat.Stat(diff)
        mean_diff = sum(stat.mean) / 3.0
        max_diff = max(float(hi) for _, hi in stat.extrema)
    return round(mean_diff, 4), round(max_diff, 2), False


def build_contact_sheet(
    image_paths: list[Path],
    labels: list[str],
    output_path: Path,
    cols: int,
    tile_w: int,
    tile_h: int,
) -> Path:
    """Tile frames into a labeled contact sheet preserving the requested tile aspect ratio."""
    if not image_paths:
        return output_path
    rows = (len(image_paths) + cols - 1) // cols
    header_h = 22
    cell_h = tile_h + header_h
    sheet = Image.new("RGB", (cols * tile_w, rows * cell_h), (16, 18, 22))
    draw = ImageDraw.Draw(sheet)
    for idx, img_path in enumerate(image_paths):
        row, col = divmod(idx, cols)
        x0, y0 = col * tile_w, row * cell_h
        tag = labels[idx] if idx < len(labels) else str(idx)
        draw.rectangle([x0, y0, x0 + tile_w - 1, y0 + header_h - 1], fill=(12, 14, 18))
        draw.text((x0 + 8, y0 + 5), tag, fill=(238, 240, 244))
        with Image.open(img_path) as img:
            resized = img.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            sheet.paste(resized, (x0, y0 + header_h))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_path, format="JPEG", quality=84)
    return output_path


def build_desktop_sheets(
    frames: list[tuple[str, Path]],
    output_dir: Path,
    prefix: str,
    cols: int = 4,
    rows_per_sheet: int = 5,
) -> list[str]:
    """Emit paginated 16:9 desktop contact sheets."""
    per_sheet = cols * rows_per_sheet
    out_paths: list[str] = []
    for idx in range(0, len(frames), per_sheet):
        chunk = frames[idx : idx + per_sheet]
        out_file = output_dir / f"{prefix}-{idx // per_sheet:02d}.jpg"
        build_contact_sheet(
            [p for _, p in chunk],
            [lbl for lbl, _ in chunk],
            out_file,
            cols=cols,
            tile_w=DESKTOP_TILE_W,
            tile_h=DESKTOP_TILE_H,
        )
        out_paths.append(str(out_file))
    return out_paths


def build_portrait_sheet(frames: list[tuple[str, Path]], output_path: Path) -> tuple[str, float]:
    """Emit a native-aspect 390x844 portrait contact sheet (never stretched to 16:9)."""
    build_contact_sheet(
        [p for _, p in frames],
        [lbl for lbl, _ in frames],
        output_path,
        cols=4,
        tile_w=PORTRAIT_TILE_W,
        tile_h=PORTRAIT_TILE_H,
    )
    return str(output_path), round(PORTRAIT_TILE_W / PORTRAIT_TILE_H, 4)
