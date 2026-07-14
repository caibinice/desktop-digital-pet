#!/usr/bin/env python3
"""Create compact 60-frame desktop-pet animations from the approved 金团 atlas."""

from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path

from PIL import Image

CELL_WIDTH = 192
CELL_HEIGHT = 208
CELL_SIZE = (CELL_WIDTH, CELL_HEIGHT)
ACTION_FRAME_COUNT = 60
MAX_FRAME_BYTES = 1_000_000
SAFE_SCALE = 0.90
ALPHA_THRESHOLD = 112

# Atlas row and source frame count. The source atlas was generated from the user's cat references.
STATE_SOURCES = {
    "rest": (0, 6),
    "blink": (0, 6),
    "head_shake": (0, 6),
    "walk_right": (1, 8),
    "walk_left": (2, 8),
    "hover": (4, 5),
}


def default_project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def extract_row(atlas: Image.Image, row: int, count: int) -> list[Image.Image]:
    frames = []
    for column in range(count):
        box = (column * CELL_WIDTH, row * CELL_HEIGHT, (column + 1) * CELL_WIDTH, (row + 1) * CELL_HEIGHT)
        frames.append(atlas.crop(box).convert("RGBA"))
    return frames


def source_pose(frames: list[Image.Image], index: int, count: int) -> Image.Image:
    """Pick a stable source pose instead of alpha-crossfading two full silhouettes.

    Tk's color-key transparency turns semi-transparent crossfade pixels into
    colored ghosts. Each exported frame therefore starts from one clean pose;
    tiny transforms below still make the 32-frame cycle feel alive.
    """
    source_index = int(index * len(frames) / count) % len(frames)
    return frames[source_index]


def pose_adjustment(image: Image.Image, state: str, index: int, frame_count: int) -> Image.Image:
    """Add small non-clipping motion while preserving a clean binary silhouette."""
    phase = 2 * math.pi * index / max(1, frame_count)
    x_shift = 0
    if state in {"rest", "blink"}:
        scale = SAFE_SCALE + 0.006 * math.sin(phase)
        y_shift = round(0.8 * math.sin(phase))
    elif state == "head_shake":
        scale = SAFE_SCALE
        y_shift = 0
    elif state == "hover":
        scale = SAFE_SCALE + 0.008 * math.sin(phase)
        y_shift = round(-2.0 * math.sin(phase))
    else:
        scale = SAFE_SCALE + 0.003 * math.sin(phase * 2)
        y_shift = round(1.0 * math.sin(phase * 2))

    target_width = max(1, round(CELL_WIDTH * scale))
    target_height = max(1, round(CELL_HEIGHT * scale))
    resized = image.resize((target_width, target_height), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", CELL_SIZE, (0, 0, 0, 0))
    x = (CELL_WIDTH - target_width) // 2 + x_shift
    y = (CELL_HEIGHT - target_height) // 2 + y_shift
    canvas.alpha_composite(resized, (x, y))
    return canvas


def harden_alpha(image: Image.Image) -> Image.Image:
    """Normalize all edges to binary alpha so color-key Tk windows stay clean."""
    rgba = image.convert("RGBA")
    red, green, blue, alpha = rgba.split()
    mask = alpha.point(lambda value: 255 if value >= ALPHA_THRESHOLD else 0)
    result = Image.merge("RGBA", (red, green, blue, mask))
    # Normalize fully transparent RGB so later resize/compositing cannot leak a key color.
    result.putalpha(mask)
    return result


def write_state(source_frames: list[Image.Image], state: str, destination: Path, frame_count: int = ACTION_FRAME_COUNT) -> dict[str, object]:
    state_dir = destination / state
    state_dir.mkdir(parents=True, exist_ok=True)
    frame_bytes: list[int] = []
    for index in range(frame_count):
        # The approved idle row already contains tiny face/head variations.
        # Use those poses directly; never translate the whole sprite sideways.
        source = source_pose(source_frames, index, frame_count)
        frame = harden_alpha(pose_adjustment(source, state, index, frame_count))
        output = state_dir / f"{index:03d}.png"
        frame.save(output, format="PNG", optimize=True, compress_level=9)
        size = output.stat().st_size
        if size >= MAX_FRAME_BYTES:
            raise RuntimeError(f"generated frame is too large ({size} bytes): {output}")
        frame_bytes.append(size)
    return {"frames": frame_count, "max_frame_bytes": max(frame_bytes), "total_bytes": sum(frame_bytes)}


def generate(atlas_path: Path, assets_root: Path, clean: bool) -> dict[str, object]:
    if not atlas_path.is_file():
        raise FileNotFoundError(f"source atlas not found: {atlas_path}")
    frames_root = assets_root / "frames"
    if clean and frames_root.exists():
        shutil.rmtree(frames_root)
    frames_root.mkdir(parents=True, exist_ok=True)

    with Image.open(atlas_path) as opened:
        atlas = opened.convert("RGBA")
    if atlas.width < CELL_WIDTH * 8 or atlas.height < CELL_HEIGHT * 5:
        raise ValueError(f"unexpected atlas size {atlas.size}; expected at least 1536x1040")

    states: dict[str, object] = {}
    for state, (row, source_count) in STATE_SOURCES.items():
        frame_count = 1 if state == "rest" else ACTION_FRAME_COUNT
        states[state] = write_state(extract_row(atlas, row, source_count), state, frames_root, frame_count)

    manifest = {
        "frame_size": list(CELL_SIZE),
        "action_frame_count": ACTION_FRAME_COUNT,
        "source_atlas": str(atlas_path),
        "states": states,
        "interpolation": "60 FPS action strips with stable poses, micro-motion, safe padding, and binary alpha",
    }
    (assets_root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    root = default_project_root()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--atlas",
        type=Path,
        default=Path(r"E:\Documents\AI\codex\hatch-pets\jintuan\final\spritesheet.webp"),
        help="approved 金团 WebP atlas",
    )
    parser.add_argument("--assets", type=Path, default=root / "assets", help="target assets directory")
    parser.add_argument("--clean", action="store_true", help="replace existing generated frame folders")
    args = parser.parse_args()
    manifest = generate(args.atlas.resolve(), args.assets.resolve(), args.clean)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
