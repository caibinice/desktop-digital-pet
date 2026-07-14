from __future__ import annotations

import json
from dataclasses import dataclass

from .paths import editable_config_file


@dataclass(frozen=True)
class AppConfig:
    display_scale: float = 0.5
    render_fps: int = 60
    always_on_top: bool = True
    alpha_threshold: int = 128
    idle_sequence_delay_seconds: float = 20.0
    idle_blink_seconds: float = 1.0
    idle_pause_seconds: float = 2.5
    idle_head_shake_seconds: float = 1.0
    idle_walk_seconds: float = 1.6
    idle_walk_distance: int = 48


def load_config() -> AppConfig:
    path = editable_config_file()
    if not path.is_file():
        return AppConfig()
    raw = json.loads(path.read_text(encoding="utf-8"))
    config = AppConfig(
        display_scale=float(raw.get("display_scale", 0.5)),
        # animation_fps is accepted as a compatibility alias for older config files.
        render_fps=int(raw.get("render_fps", raw.get("animation_fps", 60))),
        always_on_top=bool(raw.get("always_on_top", True)),
        alpha_threshold=int(raw.get("alpha_threshold", 128)),
        idle_sequence_delay_seconds=float(raw.get("idle_sequence_delay_seconds", 20.0)),
        idle_blink_seconds=float(raw.get("idle_blink_seconds", 1.0)),
        idle_pause_seconds=float(raw.get("idle_pause_seconds", 2.5)),
        idle_head_shake_seconds=float(raw.get("idle_head_shake_seconds", 1.0)),
        idle_walk_seconds=float(raw.get("idle_walk_seconds", 1.6)),
        idle_walk_distance=int(raw.get("idle_walk_distance", 48)),
    )
    if not 0.25 <= config.display_scale <= 2.0:
        raise ValueError("config display_scale must be between 0.25 and 2.0")
    if not 10 <= config.render_fps <= 120:
        raise ValueError("config render_fps must be between 10 and 120")
    if not 1 <= config.alpha_threshold <= 255:
        raise ValueError("config alpha_threshold must be between 1 and 255")
    if not 1 <= config.idle_sequence_delay_seconds <= 600:
        raise ValueError("config idle_sequence_delay_seconds must be between 1 and 600")
    for value, name in [
        (config.idle_blink_seconds, "idle_blink_seconds"),
        (config.idle_pause_seconds, "idle_pause_seconds"),
        (config.idle_head_shake_seconds, "idle_head_shake_seconds"),
        (config.idle_walk_seconds, "idle_walk_seconds"),
    ]:
        if not 0.1 <= value <= 30:
            raise ValueError(f"config {name} must be between 0.1 and 30")
    if not 1 <= config.idle_walk_distance <= 500:
        raise ValueError("config idle_walk_distance must be between 1 and 500")
    return config
