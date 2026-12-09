"""Regression coverage for Dream and Tether resource rules."""

from __future__ import annotations

import unittest

from game.runtime.combat.health import Dream, DreamAction, Tether
from game.runtime.map_loader import GameMap
from game.sdk.schema import MapData, MapObject


class DreamResourceTests(unittest.TestCase):
    def test_dream_actions_only_queue_inside_a_dream(self) -> None:
        dream = Dream(3)
        action = DreamAction("anchor_a", "open", cost=1)
        self.assertFalse(dream.queue_action(action))

        dream.begin_dream("cottage_dream")
        self.assertTrue(dream.can_act())
        self.assertTrue(dream.queue_action(action))
        self.assertEqual(dream.current, 2)

        queued = dream.wake()
        self.assertEqual(queued, [action])
        self.assertFalse(dream.in_dream)
        self.assertIsNone(dream.dream_map_id)
        self.assertFalse(dream.queue_action(action))

    def test_dream_rejects_invalid_cost_and_nested_entry(self) -> None:
        dream = Dream(3)
        dream.begin_dream("cottage_dream")
        self.assertFalse(dream.queue_action(DreamAction("a", "open", cost=0)))
        self.assertFalse(dream.queue_action(DreamAction("a", "open", cost=-1)))
        with self.assertRaises(RuntimeError):
            dream.begin_dream("another_dream")
        self.assertEqual(dream.current, 3)

    def test_dream_requires_a_map_id(self) -> None:
        dream = Dream()
        with self.assertRaises(ValueError):
            dream.begin_dream("")


class TetherResourceTests(unittest.TestCase):
    def test_next_threshold_is_the_nearest_lower_threshold(self) -> None:
        tether = Tether()
        self.assertEqual(tether.next_threshold()[0:2], (60, "autowalk"))
        tether.set_value(58)
        self.assertEqual(tether.next_threshold()[0:2], (40, "autocast"))
        tether.set_value(0)
        self.assertIsNone(tether.next_threshold())

    def test_thresholds_cross_once_and_activate(self) -> None:
        tether = Tether()
        self.assertEqual(tether.threshold_crossed(100, 59), ["autowalk"])
        tether.set_value(59)
        self.assertTrue(tether.is_hook_active("autowalk"))
        self.assertFalse(tether.is_hook_active("autocast"))

    def test_negative_spend_and_recovery_are_ignored(self) -> None:
        tether = Tether()
        tether.spend(-20)
        self.assertEqual(tether.current, 100)
        tether.set_value(40)
        tether.recover(-10)
        self.assertEqual(tether.current, 40)
        tether.spend(1000)
        self.assertEqual(tether.current, 0)
        tether.recover(1000)
        self.assertEqual(tether.current, 100)


class DreamAnchorTests(unittest.TestCase):
    def make_map(self) -> GameMap:
        seal = MapObject(
            type="seal",
            id="seal_a",
            x=1,
            y=1,
            data={"becomes": "path", "removes_collision": True},
        )
        anchor = MapObject(
            type="dream_anchor",
            id="anchor_a",
            x=0,
            y=0,
            data={"real_object": "seal_a"},
        )
        data = MapData(
            id="test",
            name="Test",
            type="town",
            width=3,
            height=3,
            tile=32,
            palette=["grass", "path"],
            layers={
                "ground": [0] * 9,
                "decor": [-1] * 9,
                "collision": [0, 0, 0, 0, 1, 0, 0, 0, 0],
            },
            objects=[seal, anchor],
        )
        return GameMap(data)

    def test_open_action_resolves_the_real_object_and_anchor(self) -> None:
        game_map = self.make_map()
        action = DreamAction("anchor_a", "open")
        changed = game_map.apply_dream_actions([action])

        self.assertEqual(changed, [(1, 1)])
        self.assertFalse(game_map.blocked(1, 1))
        self.assertEqual(game_map.decor_value(1, 1), 1)
        self.assertIn("seal_a", game_map.resolved)
        self.assertIn("anchor_a", game_map.resolved)

    def test_permanent_anchor_cannot_be_reused(self) -> None:
        game_map = self.make_map()
        action = DreamAction("anchor_a", "open")
        game_map.apply_dream_actions([action])
        changed_again = game_map.apply_dream_actions([action])
        self.assertEqual(changed_again, [])

    def test_unknown_action_does_not_consume_anchor(self) -> None:
        game_map = self.make_map()
        changed = game_map.apply_dream_actions(
            [DreamAction("anchor_a", "teleport")]
        )
        self.assertEqual(changed, [])
        self.assertNotIn("anchor_a", game_map.resolved)


class DreamreachIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from game.core.paths import WORLDS_DIR
        from tests.support import boot_pygame
        from game.sdk.loader import World
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "_template")

    def test_cottage_dream_opens_the_source_world_anchor(self) -> None:
        from game.runtime.world_scene import WorldScene
        from tests.support import FakeApp

        scene = WorldScene(
            FakeApp(), self.world,
            start_map="cottage", start_x=9, start_y=8,
        )
        scene.on_enter()
        assert scene.player is not None

        scene.player.place_at(3, 2, "down")
        scene._sleep()
        self.assertEqual(scene.map_id, "cottage_dream")
        self.assertTrue(scene.player.dream.in_dream)

        scene.player.place_at(8, 4, "left")
        self.assertTrue(scene._try_dream_anchor())
        self.assertEqual(scene.player.dream.current, 2)
        self.assertEqual(len(scene.player.dream.pending_actions), 1)

        scene.apply_dream_actions()
        self.assertEqual(scene.map_id, "cottage")
        self.assertFalse(scene.player.dream.in_dream)
        self.assertFalse(scene.game_map.blocked(3, 8))
        self.assertIn("rock_cottage", scene.game_map.resolved)
        self.assertEqual(scene.player.tether.current, 99)


if __name__ == "__main__":
    unittest.main()
