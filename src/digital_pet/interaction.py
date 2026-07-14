from __future__ import annotations


def drag_state_for_delta(delta_x: int) -> str:
    """Choose a directional walking animation for a horizontal drag."""
    return "walk_right" if delta_x >= 0 else "walk_left"


def drag_state_for_motion(last_x: int, current_x: int, minimum_delta: int = 2) -> str | None:
    """Use the most recent pointer movement, not the original press position.

    This lets an ongoing drag switch from left-walk to right-walk immediately
    when the user reverses direction without releasing the mouse button.
    """
    delta_x = current_x - last_x
    if abs(delta_x) < minimum_delta:
        return None
    return drag_state_for_delta(delta_x)
