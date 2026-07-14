from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from digital_pet.assets import STATE_FRAME_COUNTS, STATE_NAMES, validate_assets  # noqa: E402
from digital_pet.interaction import drag_state_for_delta, drag_state_for_motion  # noqa: E402


class AssetContractTests(unittest.TestCase):
    def test_all_animation_assets_follow_contract(self) -> None:
        report = validate_assets()
        self.assertGreater(report["total_bytes"], 0)
        for state in STATE_NAMES:
            self.assertEqual(report["states"][state]["frames"], STATE_FRAME_COUNTS[state])

    def test_drag_direction(self) -> None:
        self.assertEqual(drag_state_for_delta(-1), "walk_left")
        self.assertEqual(drag_state_for_delta(0), "walk_right")
        self.assertEqual(drag_state_for_delta(1), "walk_right")

    def test_drag_direction_changes_without_mouse_release(self) -> None:
        self.assertEqual(drag_state_for_motion(100, 92), "walk_left")
        self.assertEqual(drag_state_for_motion(92, 102), "walk_right")
        self.assertIsNone(drag_state_for_motion(102, 103))


if __name__ == "__main__":
    unittest.main()
