from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "DigitalPet"


def project_root() -> Path:
    """Return the source-tree root when running from Python."""
    return Path(__file__).resolve().parents[2]


def resource_root() -> Path:
    """Return the PyInstaller resource directory or the source project root."""
    bundled = getattr(sys, "_MEIPASS", None)
    return Path(bundled) if bundled else project_root()


def assets_root() -> Path:
    return resource_root() / "assets"


def editable_config_file() -> Path:
    """Keep configuration beside the EXE so portable users can edit it directly."""
    from_environment = os.environ.get("DIGITAL_PET_CONFIG")
    if from_environment:
        return Path(from_environment).expanduser().resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "config.json"
    return project_root() / "config.json"


def runtime_root() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def pid_file() -> Path:
    return runtime_root() / "digital_pet.pid"


def log_file() -> Path:
    return runtime_root() / "digital_pet.log"
