"""Data-driven dialogue and Stage-mode presentation for world stories.

The story director owns presentation only. Branching and flag changes remain in
DialogueSession, while stage sets and shots are ordinary world-package JSON.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pygame

from ..core.assets import SpriteSheet
from ..core.palette import rgb
from ..sdk.dialogue import DialogueSession
from ..sdk.schema import WorldError
from .grid import TILE


def _wrap(font, text: str, max_width: int) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else current + " " + word
        if current and font.measure(candidate)[0] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]


class StoryDirector:
    """Small portrait dialogue box and skippable, keyboard-only Stage renderer."""

    __slots__ = (
        "world", "app", "state", "characters", "sheets", "player_sheet",
        "dialogue", "dialogue_id", "choice_index", "stage", "stage_id",
        "shot_index", "shot_timer", "stage_skip", "last_speaker", "completed_stage",
        "stage_transition", "stage_transition_timer",
    )

    def __init__(self, world, app, state: dict[str, Any], player_sheet: SpriteSheet):
        self.world = world
        self.app = app
        self.state = state
        self.characters = world.load_characters()
        self.sheets: dict[str, SpriteSheet] = {}
        self.player_sheet = player_sheet
        self.dialogue: DialogueSession | None = None
        self.dialogue_id = ""
        self.choice_index = 0
        self.stage: dict[str, Any] | None = None
        self.stage_id = ""
        self.shot_index = 0
        self.shot_timer = 0.0
        self.stage_skip = False
        self.last_speaker = ""
        self.completed_stage = ""
        self.stage_transition = "idle"
        self.stage_transition_timer = 0.0

    @property
    def busy(self) -> bool:
        return self.dialogue is not None or self.stage is not None or self.stage_transition == "grid_in"

    @property
    def in_stage(self) -> bool:
        return self.stage is not None

    def start_dialogue(self, dialogue_id: str) -> bool:
        try:
            data = self.world.load_dialogue(dialogue_id)
            names = tuple(
                self.characters[key].name
                for key in sorted(self.characters)
                if key in self.state.get("party", {}).get("joined", [])
            )
            self.dialogue = DialogueSession(
                data, self.state,
                player_name=str(self.world.manifest.raw.get("player_name", "Traveler")),
                party_names=names
            )
        except (WorldError, ValueError, TypeError) as exc:
            self.app.scene.party_message = f"Dialogue unavailable: {exc}"
            return False
        self.dialogue_id = dialogue_id
        self.choice_index = 0
        return self.dialogue.current is not None

    def start_stage(self, stage_id: str) -> bool:
        if not stage_id or not stage_id.replace("_", "").isalnum():
            return False
        path = self.world.path / "stages" / f"{stage_id}.json"
        if not path.is_file():
            return False
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        if not isinstance(raw, dict) or raw.get("id") != stage_id:
            return False
        shots = raw.get("shots")
        if not isinstance(shots, list) or not shots:
            return False
        self.stage = raw
        self.stage_id = stage_id
        self.shot_index = 0
        self.shot_timer = 0.0
        self.stage_skip = False
        self.stage_transition = "in"
        self.stage_transition_timer = 0.0
        return True

    def finish_stage(self, skipped: bool = False) -> None:
        if self.stage is None:
            return
        completed_id = self.stage_id
        complete = self.stage.get("on_complete", {})
        if isinstance(complete, dict):
            flags = complete.get("set", {})
            if isinstance(flags, dict):
                self.state.setdefault("flags", {}).update(flags)
            items_to_add = complete.get("items", {})
            if isinstance(items_to_add, dict):
                for item_id, count in items_to_add.items():
                    if isinstance(count, int) and not isinstance(count, bool) and count > 0:
                        items = self.state.setdefault("items", {})
                        current = items.get(item_id, 0)
                        items[item_id] = max(0, current if isinstance(current, int) else 0) + count
            party_join = complete.get("party_join", [])
            if isinstance(party_join, list):
                party = self.state.setdefault("party", {})
                if not isinstance(party, dict):
                    party = {}
                    self.state["party"] = party
                joined = party.setdefault("joined", [])
                if isinstance(joined, list):
                    party["joined"] = sorted(set(joined) | {item for item in party_join if isinstance(item, str)})
        self.state.setdefault("flags", {})[f"stage_{self.stage_id}_seen"] = True
        if skipped:
            self.state.setdefault("flags", {})[f"stage_{self.stage_id}_skipped"] = True
        self.stage = None
        self.stage_id = ""
        self.stage_transition = "grid_in"
        self.stage_transition_timer = 0.0
        self.completed_stage = completed_id

    def take_completed_stage(self) -> str:
        completed = self.completed_stage
        self.completed_stage = ""
        return completed

    def update(self, dt: float, keys) -> None:
        if self.stage is None and self.stage_transition == "grid_in":
            self.stage_transition_timer += dt
            if self.stage_transition_timer >= 0.7:
                self.stage_transition = "idle"
                self.stage_transition_timer = 0.0
            return
        if self.stage is not None:
            if self.stage_transition in {"in", "out"}:
                self.stage_transition_timer += dt
                if self.stage_transition_timer >= 0.7:
                    if self.stage_transition == "in":
                        self.stage_transition = "idle"
                        self.stage_transition_timer = 0.0
                    else:
                        self.finish_stage(skipped=self.stage_skip)
                return
            self.shot_timer += dt
            if keys.hit(pygame.K_ESCAPE):
                self.stage_skip = True
                self.stage_transition = "out"
                self.stage_transition_timer = 0.0
                return
            if keys.hit(pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                shots = self.stage["shots"]
                self.shot_index += 1
                self.shot_timer = 0.0
                if self.shot_index >= len(shots):
                    self.stage_skip = False
                    self.stage_transition = "out"
                    self.stage_transition_timer = 0.0
            return

        if self.dialogue is None:
            return
        line = self.dialogue.current
        if line is None:
            self.dialogue = None
            return
        if line.choices:
            if keys.hit(pygame.K_UP, pygame.K_w):
                self.choice_index = (self.choice_index - 1) % len(line.choices)
            if keys.hit(pygame.K_DOWN, pygame.K_s):
                self.choice_index = (self.choice_index + 1) % len(line.choices)
            if keys.hit(pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                self.dialogue.advance(self.choice_index)
                self.choice_index = 0
        elif keys.hit(pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
            self.dialogue.advance()
        if self.dialogue is not None and self.dialogue.finished:
            self.dialogue = None

    def _speaker_name(self, speaker: str) -> str:
        if speaker in ("", "narrator"):
            return " "
        if speaker == self.world.manifest.playable:
            return str(self.world.manifest.raw.get("player_name", "Player"))
        definition = self.characters.get(speaker)
        return definition.name if definition else speaker.replace("_", " ").title()

    def draw_dialogue(self, canvas: pygame.Surface) -> None:
        if self.dialogue is None or self.dialogue.current is None:
            return
        line = self.dialogue.current
        panel = pygame.Rect(20, 220, 600, 126)
        shade = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(shade, (7, 14, 23, 238), shade.get_rect(), border_radius=9)
        canvas.blit(shade, panel.topleft)
        pygame.draw.rect(canvas, rgb("line"), panel, 1, border_radius=9)
        pygame.draw.line(canvas, rgb("cyan"), (panel.x + 12, panel.y + 1), (panel.x + 104, panel.y + 1), 2)

        name = self._speaker_name(line.speaker)
        sheet = self._sheet(line.speaker) if line.speaker not in ("", "narrator") else None
        if sheet is not None:
            portrait = pygame.transform.scale(sheet.frame(0, 0), (40, 40))
            canvas.blit(portrait, (panel.x + 16, panel.y + 35))
        else:
            pygame.draw.circle(canvas, rgb("teal"), (panel.x + 36, panel.y + 56), 19)
            pygame.draw.circle(canvas, rgb("cyan"), (panel.x + 36, panel.y + 56), 13, 1)
            pygame.draw.circle(canvas, rgb("gold"), (panel.x + 36, panel.y + 56), 4)

        name_width = max(94, self.app.font_big.measure(name.upper())[0] + 18)
        name_rect = pygame.Rect(panel.x + 68, panel.y + 12, min(190, name_width), 20)
        pygame.draw.rect(canvas, rgb("panel_hi"), name_rect, border_radius=5)
        self.app.font_big.draw(canvas, name.upper(), name_rect.x + 8, name_rect.y + 5)

        body = _wrap(self.app.font, line.text, 500)
        for index, text in enumerate(body[:3]):
            self.app.font.draw(canvas, text, panel.x + 68, panel.y + 40 + index * 12)
        if line.choices:
            start_y = panel.y + (84 if len(body) <= 2 else 72)
            for index, choice in enumerate(line.choices[:3]):
                y = start_y + index * 12
                if index == self.choice_index:
                    pygame.draw.rect(canvas, rgb("teal"), (panel.x + 64, y - 2, 514, 12), border_radius=4)
                    pygame.draw.rect(canvas, rgb("cyan"), (panel.x + 64, y - 1, 2, 9), border_radius=1)
                prefix = "> " if index == self.choice_index else "  "
                font = self.app.font if index == self.choice_index else self.app.font_dim
                font.draw(canvas, prefix + choice.text, panel.x + 73, y)
            self.app.font_dim.draw(canvas, "UP / DOWN  SELECT     ENTER  CONFIRM", panel.x + 350, panel.y + 112)
        else:
            self.app.font_dim.draw(canvas, "ENTER  CONTINUE", panel.x + 474, panel.y + 112)

    def _set(self) -> dict[str, Any]:
        stage = self.stage or {}
        set_id = stage.get("set", "")
        if not isinstance(set_id, str) or not set_id.replace("_", "").isalnum():
            return {}
        path = self.world.path / "stages" / f"{set_id}.json"
        if not path.is_file():
            return {}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return raw if isinstance(raw, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _sheet(self, character_id: str) -> SpriteSheet | None:
        if character_id == self.world.manifest.playable:
            return self.player_sheet
        if character_id not in self.characters:
            return None
        if character_id not in self.sheets:
            definition = self.characters[character_id]
            try:
                self.sheets[character_id] = SpriteSheet(
                    self.world.resolve_asset(definition.sprite), TILE, TILE
                )
            except (OSError, ValueError):
                return None
        return self.sheets[character_id]

    def draw_transition(self, canvas: pygame.Surface) -> None:
        if self.stage_transition != "grid_in":
            return
        progress = min(1.0, self.stage_transition_timer / 0.7)
        shade = pygame.Surface((640, 360), pygame.SRCALPHA)
        shade.fill((0, 0, 0, int(255 * (1.0 - progress))))
        canvas.blit(shade, (0, 0))

    def draw_stage(self, canvas: pygame.Surface) -> None:
        if self.stage is None:
            return
        set_data = self._set()
        sky = set_data.get("sky", [18, 23, 39])
        far = set_data.get("far", [31, 42, 58])
        mid = set_data.get("mid", [23, 31, 46])
        ground = set_data.get("ground", [17, 20, 28])
        foreground = set_data.get("foreground", [8, 11, 18])
        shots = self.stage.get("shots")
        if not isinstance(shots, list) or not shots:
            return
        # During the final shot's fade-out, update() advances shot_index
        # to len(shots). Keep rendering the last valid shot until the fade ends.
        shot_index = max(0, min(self.shot_index, len(shots) - 1))
        shot = shots[shot_index]
        camera = str(shot.get("camera", "hold"))
        drift = int(min(14.0, self.shot_timer * 8.0))
        shift = -drift if camera == "pan_left" else drift if camera == "pan_right" else 0
        if camera == "push_in":
            shift = int(min(10.0, self.shot_timer * 5.0))
        elif camera == "pull_out":
            shift = -int(min(10.0, self.shot_timer * 5.0))
        elif camera == "drift":
            shift = int((self.shot_timer * 3.0) % 7) - 3
        canvas.fill(tuple(sky) if isinstance(sky, list) and len(sky) == 3 else (18, 23, 39))
        far_colour = tuple(far) if isinstance(far, list) and len(far) == 3 else (31, 42, 58)
        mid_colour = tuple(mid) if isinstance(mid, list) and len(mid) == 3 else (23, 31, 46)
        ground_colour = tuple(ground) if isinstance(ground, list) and len(ground) == 3 else (17, 20, 28)
        front_colour = tuple(foreground) if isinstance(foreground, list) and len(foreground) == 3 else (8, 11, 18)
        pygame.draw.polygon(canvas, far_colour, [(0, 218), (90 + shift // 3, 145), (190, 210), (330 + shift // 4, 132), (470, 205), (560 + shift // 3, 155), (640, 215), (640, 360), (0, 360)])
        pygame.draw.polygon(canvas, mid_colour, [(0, 248), (105 + shift // 2, 194), (210, 238), (355 + shift // 2, 178), (510, 236), (640, 190), (640, 360), (0, 360)])
        pygame.draw.rect(canvas, ground_colour, (0, 250, 640, 110))
        pygame.draw.polygon(canvas, front_colour, [(0, 330), (105, 306), (210, 334), (370, 310), (500, 338), (640, 316), (640, 360), (0, 360)])
        cast = self.stage.get("cast", {})
        positions: dict[str, int] = {}
        depth_slots = {"back": (172, 1), "mid": (196, 2), "front": (218, 3)}
        if isinstance(cast, dict):
            cast_items = list(cast.items())
            spacing = 520 / max(1, len(cast_items))
            for index, (character_id, depth) in enumerate(cast_items):
                y, scale = depth_slots.get(depth, depth_slots["mid"])
                centre = int(60 + spacing * (index + 0.5))
                positions[character_id] = centre
                sheet = self._sheet(character_id)
                if sheet is not None:
                    frame = sheet.frame(0, 0)
                    if scale > 1:
                        frame = pygame.transform.scale(frame, (TILE * scale, TILE * scale))
                    canvas.blit(frame, (centre - frame.get_width() // 2, y - frame.get_height() + TILE))
                else:
                    pygame.draw.rect(canvas, (8, 10, 17), (centre - 14, y - 40, 28, 40))
        focus = shot.get("focus", "")
        focus_x = positions.get(focus, 320)
        halo = pygame.Surface((160, 180), pygame.SRCALPHA)
        pygame.draw.ellipse(halo, (235, 151, 75, 24), (0, 0, 160, 180))
        canvas.blit(halo, (focus_x - 65, 130))
        fire_x = int(set_data.get("fire_x", 320))
        pygame.draw.ellipse(canvas, (71, 44, 29), (fire_x - 32, 285, 64, 12))
        pygame.draw.polygon(canvas, (218, 107, 48), [(fire_x, 248), (fire_x - 10, 281), (fire_x + 8, 281)])
        pygame.draw.polygon(canvas, (255, 196, 106), [(fire_x, 259), (fire_x - 4, 280), (fire_x + 4, 280)])
        for index in range(7):
            px = (index * 83 + int(self.shot_timer * (22 + index * 2))) % 640
            py = 236 - ((index * 19 + int(self.shot_timer * 26)) % 76)
            pygame.draw.circle(canvas, (206, 126, 66), (px, py), 1)
        title = str(self.stage.get("title", self.stage_id)).upper()
        self.app.font_dim.draw(canvas, title, 18, 14)
        line = shot
        speaker = self._speaker_name(str(line.get("speaker", "narrator")))
        panel = pygame.Rect(20, 266, 600, 80)
        panel_surface = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(panel_surface, (7, 14, 23, 238), panel_surface.get_rect(), border_radius=9)
        canvas.blit(panel_surface, panel.topleft)
        pygame.draw.rect(canvas, rgb("line"), panel, 1, border_radius=9)
        pygame.draw.line(canvas, rgb("cyan"), (panel.x + 12, panel.y + 1), (panel.x + 104, panel.y + 1), 2)
        pygame.draw.rect(canvas, rgb("panel_hi"), (panel.x + 14, panel.y + 10, 180, 19), border_radius=5)
        self.app.font_big.draw(canvas, speaker.upper(), panel.x + 23, panel.y + 15)
        for index, text in enumerate(_wrap(self.app.font, str(line.get("text", "")), 548)[:2]):
            self.app.font.draw(canvas, text, panel.x + 18, panel.y + 37 + index * 12)
        self.app.font_dim.draw(canvas, "ESC SKIP  /  ENTER CONTINUE", panel.x + 410, panel.y + 63)
        if self.stage_transition in {"in", "out"}:
            progress = min(1.0, self.stage_transition_timer / 0.7)
            alpha = int(255 * (1.0 - progress if self.stage_transition == "in" else progress))
            shade = pygame.Surface((640, 360), pygame.SRCALPHA)
            shade.fill((0, 0, 0, alpha))
            canvas.blit(shade, (0, 0))
