from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
import time
import tkinter as tk
from dataclasses import asdict, dataclass
from logging.handlers import RotatingFileHandler
from typing import Any

from PIL import Image, ImageTk

from .assets import STATE_FRAME_COUNTS, STATE_NAMES, frame_paths, validate_assets
from .config import AppConfig, load_config
from .instance import SingleInstance
from .interaction import drag_state_for_motion
from .paths import editable_config_file, log_file, pid_file

BASE_WIDTH = 192
BASE_HEIGHT = 208
TRANSPARENT_COLOR = "#00ff00"


@dataclass(frozen=True)
class IdleStep:
    state: str
    duration_seconds: float
    move_x: int = 0


def configure_logging(debug: bool) -> logging.Logger:
    logger = logging.getLogger("digital_pet")
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    if logger.handlers:
        return logger
    handler = RotatingFileHandler(log_file(), maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    if debug:
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        logger.addHandler(console)
    return logger


def write_pid() -> None:
    pid_file().write_text(str(os.getpid()), encoding="ascii")


def clear_pid() -> None:
    path = pid_file()
    try:
        if path.is_file() and path.read_text(encoding="ascii").strip() == str(os.getpid()):
            path.unlink()
    except OSError:
        pass


class DigitalPetWindow:
    def __init__(self, logger: logging.Logger, config: AppConfig, auto_exit_seconds: float | None = None) -> None:
        self.logger = logger
        self.config = config
        self.config_path = editable_config_file()
        self.config_mtime_ns = self._config_mtime_ns()
        self.next_config_check_at = 0.0
        self.window_width, self.window_height = self._scaled_size(config)

        self.root = tk.Tk(className="DigitalPet")
        self.root.overrideredirect(True)
        self.root.configure(bg=TRANSPARENT_COLOR)
        self.root.wm_attributes("-topmost", config.always_on_top)
        self.root.wm_attributes("-transparentcolor", TRANSPARENT_COLOR)
        self.root.resizable(False, False)

        screen_x = max(0, self.root.winfo_screenwidth() - self.window_width - 36)
        screen_y = max(0, self.root.winfo_screenheight() - self.window_height - 96)
        self.root.geometry(f"{self.window_width}x{self.window_height}+{screen_x}+{screen_y}")

        self.animations = self._load_animations()
        self.state = "rest"
        self.frame_index = 0
        self.running = True
        self.pointer_inside = False
        self.dragging = False
        self.drag_origin: tuple[int, int, int, int] | None = None
        self.last_drag_x: int | None = None

        self.last_user_activity_at = time.monotonic()
        self.idle_steps: tuple[IdleStep, ...] = ()
        self.idle_step_index: int | None = None
        self.idle_step_started_at = 0.0
        self.idle_step_origin: tuple[int, int] | None = None

        self.label = tk.Label(
            self.root,
            image=self.animations[self.state][0],
            bg=TRANSPARENT_COLOR,
            borderwidth=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self.label.pack(fill="both", expand=True)
        self._bind_events()
        self.logger.info("config loaded from %s: %s", self.config_path, asdict(config))

        if auto_exit_seconds is not None:
            self.root.after(max(1, int(auto_exit_seconds * 1000)), self.close)
        self.root.after(0, self._tick)

    @staticmethod
    def _scaled_size(config: AppConfig) -> tuple[int, int]:
        return max(1, round(BASE_WIDTH * config.display_scale)), max(1, round(BASE_HEIGHT * config.display_scale))

    def _config_mtime_ns(self) -> int | None:
        try:
            return self.config_path.stat().st_mtime_ns
        except OSError:
            return None

    def _load_animations(self) -> dict[str, list[ImageTk.PhotoImage]]:
        animations: dict[str, list[ImageTk.PhotoImage]] = {}
        for state in STATE_NAMES:
            frames: list[ImageTk.PhotoImage] = []
            for path in frame_paths(state):
                with Image.open(path) as opened:
                    frames.append(ImageTk.PhotoImage(self._prepare_frame(opened.convert("RGBA"))))
            expected_count = STATE_FRAME_COUNTS[state]
            if len(frames) != expected_count:
                raise RuntimeError(f"{state} animation did not load {expected_count} frames")
            animations[state] = frames
        return animations

    def _prepare_frame(self, image: Image.Image) -> Image.Image:
        """Scale then map the binary alpha mask to the exact Windows key color."""
        if image.size != (self.window_width, self.window_height):
            image = image.resize((self.window_width, self.window_height), Image.Resampling.LANCZOS)
        rgb = image.convert("RGB")
        alpha = image.getchannel("A").point(lambda value: 255 if value >= self.config.alpha_threshold else 0)
        keyed = Image.new("RGB", image.size, TRANSPARENT_COLOR)
        keyed.paste(rgb, mask=alpha)
        return keyed

    def _bind_events(self) -> None:
        self.label.bind("<Enter>", self._on_enter)
        self.label.bind("<Leave>", self._on_leave)
        self.label.bind("<ButtonPress-1>", self._on_press)
        self.label.bind("<B1-Motion>", self._on_drag)
        self.label.bind("<ButtonRelease-1>", self._on_release)
        self.label.bind("<Double-Button-1>", self._on_double_click)
        self.label.bind("<Button-3>", self._on_context_menu)

    def _set_state(self, state: str) -> None:
        if state not in self.animations:
            raise ValueError(f"unknown state: {state}")
        if state != self.state:
            self.logger.debug("state %s -> %s", self.state, state)
            self.state = state
            self.frame_index = 0

    def _idle_plan(self) -> tuple[IdleStep, ...]:
        return (
            IdleStep("blink", self.config.idle_blink_seconds),
            IdleStep("rest", self.config.idle_pause_seconds),
            IdleStep("head_shake", self.config.idle_head_shake_seconds),
            IdleStep("rest", self.config.idle_pause_seconds),
            IdleStep("walk_left", self.config.idle_walk_seconds, -self.config.idle_walk_distance),
            IdleStep("rest", self.config.idle_pause_seconds),
            IdleStep("walk_right", self.config.idle_walk_seconds, self.config.idle_walk_distance),
        )

    def _start_idle_flow(self, now: float) -> None:
        self.idle_steps = self._idle_plan()
        self.idle_step_index = 0
        self._start_idle_step(now)
        self.logger.info("idle flow started")

    def _start_idle_step(self, now: float) -> None:
        if self.idle_step_index is None:
            return
        step = self.idle_steps[self.idle_step_index]
        self.idle_step_started_at = now
        self.idle_step_origin = (self.root.winfo_x(), self.root.winfo_y())
        self._set_state(step.state)

    def _cancel_idle_flow(self) -> None:
        if self.idle_step_index is not None:
            self.logger.debug("idle flow cancelled")
        self.idle_steps = ()
        self.idle_step_index = None
        self.idle_step_origin = None

    def _update_idle_flow(self, now: float) -> None:
        if self.idle_step_index is None:
            return
        step = self.idle_steps[self.idle_step_index]
        elapsed = now - self.idle_step_started_at
        progress = min(1.0, elapsed / step.duration_seconds)
        if step.move_x and self.idle_step_origin:
            # Smoothstep keeps autonomous strolls natural at 60 FPS.
            eased = progress * progress * (3 - 2 * progress)
            start_x, start_y = self.idle_step_origin
            max_x = max(0, self.root.winfo_screenwidth() - self.window_width)
            target_x = min(max(0, start_x + round(step.move_x * eased)), max_x)
            self.root.geometry(f"+{target_x}+{start_y}")
        if progress < 1.0:
            return
        self.idle_step_index += 1
        if self.idle_step_index >= len(self.idle_steps):
            self._cancel_idle_flow()
            self.last_user_activity_at = now
            self._set_state("rest")
            return
        self._start_idle_step(now)

    def _register_user_activity(self) -> None:
        self.last_user_activity_at = time.monotonic()
        self._cancel_idle_flow()

    def _drive_idle_behavior(self, now: float) -> None:
        if self.dragging or self.pointer_inside:
            return
        if self.idle_step_index is not None:
            self._update_idle_flow(now)
        elif now - self.last_user_activity_at >= self.config.idle_sequence_delay_seconds:
            self._start_idle_flow(now)

    def _reload_config_if_changed(self, now: float) -> None:
        if now < self.next_config_check_at:
            return
        self.next_config_check_at = now + 1.0
        current_mtime = self._config_mtime_ns()
        if current_mtime == self.config_mtime_ns:
            return
        try:
            new_config = load_config()
        except Exception as error:
            self.logger.exception("config reload failed; keeping current settings: %s", error)
            self.config_mtime_ns = current_mtime
            return

        previous = self.config
        self.config = new_config
        self.config_mtime_ns = current_mtime
        self.root.wm_attributes("-topmost", new_config.always_on_top)
        if (previous.display_scale, previous.alpha_threshold) != (new_config.display_scale, new_config.alpha_threshold):
            position_x, position_y = self.root.winfo_x(), self.root.winfo_y()
            self.window_width, self.window_height = self._scaled_size(new_config)
            self.animations = self._load_animations()
            self.frame_index = 0
            self.label.configure(image=self.animations[self.state][0])
            self.root.geometry(f"{self.window_width}x{self.window_height}+{position_x}+{position_y}")
        self._cancel_idle_flow()
        self.last_user_activity_at = now
        self.logger.info("config hot-reloaded from %s: %s", self.config_path, asdict(new_config))

    def _tick(self) -> None:
        if not self.running:
            return
        now = time.monotonic()
        self._reload_config_if_changed(now)
        self._drive_idle_behavior(now)
        frames = self.animations[self.state]
        self.label.configure(image=frames[self.frame_index])
        self.frame_index = (self.frame_index + 1) % len(frames)
        self.root.after(max(1, round(1000 / self.config.render_fps)), self._tick)

    def _on_enter(self, _event: tk.Event[Any]) -> None:
        self.pointer_inside = True
        self._register_user_activity()
        if not self.dragging:
            self._set_state("hover")

    def _on_leave(self, _event: tk.Event[Any]) -> None:
        self.pointer_inside = False
        self._register_user_activity()
        if not self.dragging:
            self._set_state("rest")

    def _on_press(self, event: tk.Event[Any]) -> None:
        self._register_user_activity()
        self.dragging = True
        self.drag_origin = (event.x_root, event.y_root, self.root.winfo_x(), self.root.winfo_y())
        self.last_drag_x = event.x_root

    def _on_drag(self, event: tk.Event[Any]) -> None:
        if not self.drag_origin:
            return
        self.last_user_activity_at = time.monotonic()
        pointer_x, pointer_y, window_x, window_y = self.drag_origin
        delta_x = event.x_root - pointer_x
        delta_y = event.y_root - pointer_y
        if delta_x or delta_y:
            self.root.geometry(f"+{window_x + delta_x}+{window_y + delta_y}")
        if self.last_drag_x is not None:
            movement_state = drag_state_for_motion(self.last_drag_x, event.x_root)
            if movement_state:
                self._set_state(movement_state)
                self.last_drag_x = event.x_root

    def _on_release(self, _event: tk.Event[Any]) -> None:
        self.dragging = False
        self.drag_origin = None
        self.last_drag_x = None
        self._register_user_activity()
        self._set_state("hover" if self.pointer_inside else "rest")

    def _on_double_click(self, _event: tk.Event[Any]) -> str:
        self._register_user_activity()
        self.open_calculator()
        return "break"

    def _on_context_menu(self, event: tk.Event[Any]) -> str:
        self._register_user_activity()
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="打开计算器", command=self.open_calculator)
        menu.add_separator()
        menu.add_command(label="退出金团", command=self.close)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def open_calculator(self) -> None:
        try:
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(["calc.exe"], close_fds=True, creationflags=creationflags)
            self.logger.info("calculator launched")
        except OSError as error:
            self.logger.exception("unable to launch calculator: %s", error)

    def close(self) -> None:
        if self.running:
            self.running = False
            self.root.quit()

    def run(self) -> None:
        try:
            self.root.mainloop()
        finally:
            try:
                self.root.destroy()
            except tk.TclError:
                pass


def run_application(debug: bool, auto_exit_seconds: float | None) -> int:
    logger = configure_logging(debug)
    try:
        validate_assets()
        config = load_config()
    except Exception as error:
        logger.exception("startup validation failed")
        print(f"DigitalPet resource error: {error}", file=sys.stderr)
        return 1

    guard = SingleInstance()
    if not guard.acquire():
        logger.info("another DigitalPet instance is already active")
        return 0
    try:
        write_pid()
        window = DigitalPetWindow(logger, config, auto_exit_seconds)
        window.run()
        return 0
    except Exception as error:
        logger.exception("application failed: %s", error)
        if debug:
            raise
        return 1
    finally:
        clear_pid()
        guard.release()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="金团独立桌面宠物")
    parser.add_argument("--self-test", action="store_true", help="validate deployable assets and show the effective config")
    parser.add_argument("--auto-exit", type=float, metavar="SECONDS", help="start normally then exit after N seconds")
    parser.add_argument("--debug", action="store_true", help="enable console logging and re-raise startup errors")
    args = parser.parse_args(argv)

    if args.self_test:
        try:
            print(
                json.dumps(
                    {"assets": validate_assets(), "config_file": str(editable_config_file()), "config": asdict(load_config())},
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        except Exception as error:
            print(f"self-test failed: {error}", file=sys.stderr)
            return 1
    return run_application(args.debug, args.auto_exit)


if __name__ == "__main__":
    raise SystemExit(main())
