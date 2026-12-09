"""M3: combat, damage, spells, and the enemies that use them."""

from __future__ import annotations

import unittest

import pygame

from game.core.paths import WORLDS_DIR
from game.runtime.combat.health import Health
from game.runtime.world_scene import WorldScene
from game.sdk.enemies import load_enemies
from game.sdk.loader import World
from game.sdk.spells import load_spells
from tests.support import FakeApp, boot_pygame


class CombatTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "_template")

    def make_scene(self, x: int = 16, y: int = 16, facing: str = "right") -> WorldScene:
        scene = WorldScene(
            FakeApp(), self.world,
            start_map="village", start_x=x, start_y=y, start_facing=facing,
        )
        scene.on_enter()
        scene.hint_timer = 0.0
        scene.location_timer = 0.0
        return scene

    def enemy(self, scene: WorldScene, enemy_id: str = "wolf"):
        return next(
            enemy for enemy in scene.combat.enemies
            if enemy.definition.id == enemy_id
        )

    def place_wolf(self, scene: WorldScene, tx: int, ty: int):
        wolf = self.enemy(scene, "wolf")
        wolf.place_at(tx, ty, "left")
        wolf.home_x, wolf.home_y = tx, ty
        wolf.state = "idle"
        wolf.move_timer = 0.0
        wolf.health.reset()
        return wolf

    def add_companion(
        self,
        scene: WorldScene,
        character_id: str = "bram",
        tx: int = 16,
        ty: int = 17,
    ):
        companion = scene.party._spawn(character_id, tx, ty, "down", joined=True)
        scene.party.joined.add(character_id)
        scene.party.companions.append(companion)
        return companion

    # -- data ----------------------------------------------------------------
    def test_world_loads_three_enemies_and_a_boss(self) -> None:
        enemies = load_enemies(WORLDS_DIR / "_template")
        self.assertEqual(set(enemies), {"wolf", "wisp", "brambleling", "warden"})
        self.assertGreater(enemies["warden"].health, enemies["wolf"].health)

    def test_world_loads_emberlight(self) -> None:
        spells = load_spells(self.world.path, self.world.manifest.spells_start)
        self.assertIn("emberlight", spells)
        self.assertEqual(spells["emberlight"].mana, 2)
        self.assertIn("bramble", spells["emberlight"].opens)

    def test_village_spawns_enemies_and_cottage_does_not(self) -> None:
        village = self.make_scene()
        self.assertEqual(len(village.combat.enemies), 6)
        cottage = WorldScene(FakeApp(), self.world)
        cottage.on_enter()
        self.assertEqual(len(cottage.combat.enemies), 0)

    # -- player attack --------------------------------------------------------
    def test_player_attack_hits_enemy_in_front(self) -> None:
        scene = self.make_scene(16, 16, "right")
        wolf = self.place_wolf(scene, 17, 16)
        hit = scene.combat.player_attack(scene.player, scene.party)
        self.assertTrue(hit)
        self.assertEqual(wolf.health.hp, wolf.health.maximum - 3)
        self.assertGreater(scene.combat.attack_timer, 0.0)

    def test_player_attack_has_a_cooldown(self) -> None:
        scene = self.make_scene(16, 16, "right")
        wolf = self.place_wolf(scene, 17, 16)
        scene.combat.player_attack(scene.player, scene.party)
        hp = wolf.health.hp
        self.assertFalse(scene.combat.player_attack(scene.player, scene.party))
        self.assertEqual(wolf.health.hp, hp)

    def test_player_attack_misses_behind(self) -> None:
        scene = self.make_scene(16, 16, "right")
        wolf = self.place_wolf(scene, 15, 16)
        self.assertFalse(scene.combat.player_attack(scene.player, scene.party))
        self.assertEqual(wolf.health.hp, wolf.health.maximum)

    def test_knockback_obeys_collision(self) -> None:
        scene = self.make_scene()
        wolf = self.place_wolf(scene, 5, 5)
        scene.game_map.collision[5 * scene.game_map.width + 4] = 1
        try:
            scene.combat._knockback(wolf, 6, 5)
            self.assertEqual((wolf.tx, wolf.ty), (5, 5))
        finally:
            scene.game_map.collision[5 * scene.game_map.width + 4] = 0

    # -- health ---------------------------------------------------------------
    def test_invulnerability_window(self) -> None:
        health = Health(10)
        self.assertTrue(health.hurt(3))
        self.assertFalse(health.hurt(3))
        self.assertEqual(health.hp, 7)
        health.tick(0.3)
        self.assertTrue(health.hurt(3))
        self.assertEqual(health.hp, 4)

    def test_zero_health_downs_and_revives(self) -> None:
        health = Health(6)
        health.hurt(99)
        self.assertTrue(health.downed)
        self.assertEqual(health.hp, 0)
        health.tick(8.1)
        self.assertFalse(health.downed)
        self.assertEqual(health.hp, 3)

    # -- magic ----------------------------------------------------------------
    def test_cast_costs_mana_and_hits_at_range(self) -> None:
        scene = self.make_scene(16, 16, "right")
        wisp = self.enemy(scene, "wisp")
        wisp.place_at(18, 16, "left")
        wisp.health.reset()
        mana = scene.player.mana
        self.assertTrue(scene.combat.player_cast(scene.player, scene.party))
        self.assertEqual(wisp.health.hp, wisp.health.maximum - 4)
        self.assertEqual(scene.player.mana, mana - 2)
        self.assertGreater(scene.combat.cast_timer, 0.0)

    def test_cast_burns_bramble_open(self) -> None:
        scene = self.make_scene(24, 18, "right")
        self.assertTrue(scene.game_map.blocked(25, 18))
        self.assertTrue(scene.combat.player_cast(scene.player, scene.party))
        self.assertIn("bramble_pond", scene.game_map.resolved)
        self.assertFalse(scene.game_map.blocked(25, 18))

    def test_cast_refused_without_mana(self) -> None:
        scene = self.make_scene(24, 18, "right")
        scene.player.mana = 1
        self.assertFalse(scene.combat.player_cast(scene.player, scene.party))
        self.assertNotIn("bramble_pond", scene.game_map.resolved)

    def test_cast_does_not_reopen_a_resolved_bramble(self) -> None:
        scene = self.make_scene(24, 18, "right")
        scene.combat.player_cast(scene.player, scene.party)
        self.assertIn("bramble_pond", scene.game_map.resolved)
        scene.combat.cast_timer = 0.0
        scene.player.mana = scene.player.max_mana
        self.assertFalse(scene.combat.player_cast(scene.player, scene.party))

    # -- enemies --------------------------------------------------------------
    def test_combat_wakes_when_an_enemy_notices_the_player(self) -> None:
        scene = self.make_scene(16, 16, "right")
        self.assertFalse(scene.combat.in_combat)
        self.place_wolf(scene, 18, 16)
        for _ in range(5):
            scene.combat.update(1 / 60, scene.player, scene.party)
        self.assertTrue(scene.combat.in_combat)

    def test_dead_enemy_leaves_the_field(self) -> None:
        scene = self.make_scene(16, 16, "right")
        wolf = self.place_wolf(scene, 17, 16)
        wolf.health.hurt(99)
        scene.combat.update(1 / 60, scene.player, scene.party)
        self.assertNotIn(wolf, scene.combat.enemies)

    def test_enemy_chases_and_attacks(self) -> None:
        scene = self.make_scene(16, 16, "right")
        wolf = self.place_wolf(scene, 20, 16)
        closest = 99
        for _ in range(240):
            distance = abs(wolf.tx - scene.player.tx) + abs(wolf.ty - scene.player.ty)
            closest = min(closest, distance)
            scene.combat.update(1 / 60, scene.player, scene.party)
        self.assertLessEqual(closest, 1)
        self.assertLess(scene.player.health.hp, scene.player.health.maximum)

    def test_enemy_returns_home_when_player_leaves(self) -> None:
        scene = self.make_scene(16, 16, "right")
        wolf = self.place_wolf(scene, 20, 16)
        wolf.home_x, wolf.home_y = 20, 16
        scene.player.place_at(2, 2, "right")
        for _ in range(30):
            scene.combat.update(1 / 60, scene.player, scene.party)
        self.assertIn(wolf.state, ("return", "idle"))

    # -- companions -----------------------------------------------------------
    def test_companion_auto_attacks_adjacent_enemy(self) -> None:
        scene = self.make_scene(15, 16, "right")
        wolf = self.place_wolf(scene, 16, 18)
        self.add_companion(scene, "bram", 16, 17)
        scene.combat.companion_timers.clear()
        scene.combat.update(1 / 60, scene.player, scene.party)
        self.assertEqual(wolf.health.hp, wolf.health.maximum - 4)  # vanguard

    def test_downed_companion_revives_when_fight_ends(self) -> None:
        scene = self.make_scene()
        bram = self.add_companion(scene)
        bram.health.hurt(99)
        self.assertTrue(bram.health.downed)
        scene.combat.enemies.clear()
        scene.combat.update(1 / 60, scene.player, scene.party)
        self.assertFalse(bram.health.downed)
        self.assertGreater(bram.health.hp, 0)

    # -- Tether ---------------------------------------------------------------
    def test_tether_autocast_targets_nearest_enemy_without_mana(self) -> None:
        scene = self.make_scene(16, 16, "right")
        near = self.enemy(scene, "wisp")
        near.place_at(18, 16, "left")
        far = self.place_wolf(scene, 20, 16)
        scene.player.mana = 0
        near_hp = near.health.hp
        far_hp = far.health.hp

        self.assertTrue(scene.combat.autocast_nearest(scene.player, scene.party))
        self.assertEqual(near.health.hp, near_hp - scene.combat.cast_spell.damage)
        self.assertEqual(far.health.hp, far_hp)
        self.assertEqual(scene.player.mana, 0)

    def test_tether_autowalk_waits_for_each_step_to_finish(self) -> None:
        scene = self.make_scene(16, 16, "right")
        scene.combat.enemies.clear()
        scene.trigger_tether_autowalk((1, 0))
        for _ in range(30):
            scene.update(1 / 60)
        self.assertEqual((scene.player.tx, scene.player.ty), (18, 16))
        self.assertEqual(scene.autowalk_steps, 0)

    # -- death ----------------------------------------------------------------
    def test_player_death_flags_defeat_and_respawn_restores(self) -> None:
        scene = self.make_scene(16, 16, "right")
        scene.player.health.hp = 1
        scene.player.health.invuln = 0.0
        scene.combat._apply_damage(scene.player, 5, 17, 16, "enemy")
        self.assertTrue(scene.player.health.downed)
        self.assertTrue(scene.combat.player_defeated)

        scene._respawn()
        self.assertEqual(scene.player.health.hp, scene.player.health.maximum)
        self.assertEqual(scene.player.mana, scene.player.max_mana)
        self.assertFalse(scene.player.health.downed)
        self.assertFalse(scene.combat.player_defeated)


if __name__ == "__main__":
    unittest.main()
