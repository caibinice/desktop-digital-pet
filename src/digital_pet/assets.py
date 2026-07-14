from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from .paths import assets_root

FRAME_SIZE = (192, 208)
ACTION_FRAME_COUNT = 60
STATE_FRAME_COUNTS = {
    "rest": 1,
    "blink": ACTION_FRAME_COUNT,
    "head_shake": ACTION_FRAME_COUNT,
    "hover": ACTION_FRAME_COUNT,
    "walk_left": ACTION_FRAME_COUNT,
    "walk_right": ACTION_FRAME_COUNT,
}
STATE_NAMES = tuple(STATE_FRAME_COUNTS)
MAX_FRAME_BYTES = 1_000_000


class AssetValidationError(RuntimeError):
    pass


def frame_root() -> Path:
    return assets_root() / "frames"


def frame_paths(state: str) -> list[Path]:
    if state not in STATE_NAMES:
        raise ValueError(f"unknown animation state: {state}")
    return sorted((frame_root() / state).glob("*.png"))


def validate_assets() -> dict[str, object]:
    """Validate the deployable animation resource tree without creating a window."""
    manifest_path = assets_root() / "manifest.json"
    if not manifest_path.is_file():
        raise AssetValidationError(f"missing asset manifest: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("action_frame_count") != ACTION_FRAME_COUNT:
        raise AssetValidationError("asset manifest action_frame_count does not match application contract")
    if tuple(manifest.get("frame_size", ())) != FRAME_SIZE:
        raise AssetValidationError("asset manifest frame_size does not match application contract")

    result: dict[str, object] = {"states": {}, "total_bytes": 0}
    for state in STATE_NAMES:
        paths = frame_paths(state)
        expected_count = STATE_FRAME_COUNTS[state]
        if len(paths) != expected_count:
            raise AssetValidationError(f"{state} requires {expected_count} PNG frames, found {len(paths)}")
        state_bytes = 0
        for path in paths:
            size = path.stat().st_size
            if size > MAX_FRAME_BYTES:
                raise AssetValidationError(f"frame exceeds 1 MB: {path}")
            with Image.open(path) as image:
                if image.size != FRAME_SIZE:
                    raise AssetValidationError(f"wrong dimensions {image.size}: {path}")
                if image.mode not in {"RGBA", "LA", "P"}:
                    raise AssetValidationError(f"frame lacks alpha-capable mode ({image.mode}): {path}")
            state_bytes += size
        result["states"][state] = {"frames": len(paths), "bytes": state_bytes}
        result["total_bytes"] += state_bytes
    return result
