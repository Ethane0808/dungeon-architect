"""Concise guided tutorial built on the real treasure-expedition rules.

Five short beats cover the complete core loop in under a minute:
  0: Pick card 1, rotate, build B4 (+1 supply).
  1: Rotate t_junction between vine spires, seal stray door [F], build C4
     (dart trap -1 HP and wakes the guard).
  2: Walk right through both altars to unlock the vault and take the treasure
     (triggers collapse, action countdown, and a pit at C4).
  3: Head left past the guard, pick the quiet rebuild card, and patch pit C4.
  4: Escape to A4 to win.
"""

from dataclasses import replace

from engine.cards import Card, load_card_config
from engine.events import EventConfig, EventOutcome
from engine.expedition import ExpeditionSession
from engine.level import LevelConfig, SpecialRoom
from engine.models import Tile
from engine.mvp import GameStatus


class TutorialSession(ExpeditionSession):
    BUILD = (3, 1)
    SEAL_BUILD = (3, 2)
    ALTAR_A = (3, 3)
    ALTAR_B = (3, 4)
    VAULT = (3, 5)
    VINES = ((2, 2), (4, 2))
    FINAL_LESSON = 5

    def __init__(self):
        base = load_card_config()
        self._straight = next(room for room in base.room_types if room.kind == "straight")
        self._tjunction = next(room for room in base.room_types if room.kind == "t_junction")
        level = LevelConfig(
            SpecialRoom("start", (3, 0), (False, True, False, False)),
            (SpecialRoom("altar_a", self.ALTAR_A, (False, True, False, True)),
             SpecialRoom("altar_b", self.ALTAR_B, (False, True, False, True))),
            SpecialRoom("core", self.VAULT, (False, False, False, True)),
        )
        events = EventConfig((
            ("supply", EventOutcome("Dry rations hang above the flood line.", supplies_delta=1, icon="supply")),
            ("danger", EventOutcome("A dart slips through a cracked mural.", hp_delta=-1, icon="dart")),
            ("neutral", EventOutcome("Dust softens the steps of a dry well.")),
        ))
        config = replace(base, room_types=(
            replace(self._straight, event_weights=(("supply", 1),)),
        ))
        super().__init__(seed=42, config=config, level=level, event_config=events, special_weights=())

    @property
    def completed(self) -> bool:
        return self.lesson == self.FINAL_LESSON and self.status == GameStatus.WON

    def restart(self) -> None:
        self.lesson = 0
        self._set_card_pool("straight", "supply")
        super().restart()
        for row, col in self.VINES:
            self.board[row][col] = Tile("rubble", (False,) * 4)
        self._refresh_draw()
        self.objective_message = "Learn the expedition loop: build, seal, claim the treasure, and escape."

    def _set_card_pool(self, kind: str, category: str) -> None:
        template = self._straight if kind == "straight" else self._tjunction
        self.config = replace(self.config, room_types=(
            replace(template, event_weights=((category, 1),)),
        ))

    def _refresh_draw(self) -> None:
        super()._refresh_draw()
        if self.lesson == 1 and not self.draw_result.cards:
            # C4 sits between two vine spires, so unsealed T-junctions cannot fit;
            # provide the real card so the player discovers Door Seal [F] naturally.
            card = Card(self._tjunction.kind, self._tjunction.doors, "danger")
            self.draw_result = replace(self.draw_result, status="ready", cards=(card, card, card), legal_placements=())
            self.rotations = [0, 0, 0]
            self.selected_index = None

    def _valid_seal_direction(self, direction: int | None) -> bool:
        return direction in (0, 2) and self.preview_with_seal(self.SEAL_BUILD, direction)[0]

    @property
    def gap_pos(self):
        return self.rebuild_site or self.BUILD

    @property
    def gap_entry(self):
        return (self.gap_pos[0], self.gap_pos[1] + 1)

    @property
    def gap_label(self) -> str:
        return f"{chr(ord('A') + self.gap_pos[1])}{self.gap_pos[0] + 1}"

    @property
    def gap_entry_label(self) -> str:
        return f"{chr(ord('A') + self.gap_entry[1])}{self.gap_entry[0] + 1}"

    @property
    def narration(self) -> str:
        if self.status == GameStatus.LOST:
            if self.resources.hp_depleted:
                return "HP reached zero. Press N to restart the tutorial."
            return "The ruins collapsed before you escaped. Press N to restart."
        if self.lesson == 0:
            if self.selected_card is None:
                return "Pick card 1 to start building."
            if not self.selected_card.doors[3]:
                return "Press R to turn the doorway toward A4."
            return "Click green B4 to build and collect supplies."
        if self.lesson == 1:
            if self.selected_card is None:
                return "Supplies +1! Pick card 1 for C4."
            if not (self.selected_card.doors[1] and self.selected_card.doors[3]):
                return "Vine spires block N/S. Rotate with R to line up E/W."
            return "Press F to seal the door facing the vines, then build C4."
        if self.lesson == 2:
            if self.current_event is not None and self.current_event.category == "guard":
                return "Guard hit you! Keep moving right toward the altars."
            if not self.activated_altars:
                return "Dart trap (-1 HP) woke the guard. Walk right to Altar A1."
            if len(self.activated_altars) == 1:
                return "A1 lit (+1 supply). Walk right to Altar A2 to unseal the vault."
            return "Vault unlocked! Step into F4 to grab the treasure."
        if self.lesson == 3:
            if self.current_event is not None and self.current_event.category == "guard":
                return "Guard hit and knocked back! Head left to patch the pit."
            if self.player_pos != self.gap_entry:
                return "Treasure taken! B4 collapsed — head left to C4 to patch it."
            if self.selected_card is None:
                return "Card 1 is a quiet rebuild room. Select card 1."
            return "Click the green pit at B4 to rebuild the path."
        if self.lesson == 4:
            return "Path restored! Reach EXIT A4 before actions run out."
        return "You escaped with the treasure! You're ready for a real expedition."

    @property
    def lesson_target(self):
        if self.lesson == 0:
            return self.BUILD
        if self.lesson == 1:
            return self.SEAL_BUILD
        if self.lesson == 2:
            if "altar_a" not in self.activated_altars:
                return self.ALTAR_A
            if "altar_b" not in self.activated_altars:
                return self.ALTAR_B
            return self.VAULT
        if self.lesson == 3:
            return self.gap_pos if self.player_pos == self.gap_entry else self.gap_entry
        if self.lesson == 4:
            return self.level.start.pos
        return None

    def select_card(self, index: int) -> bool:
        allowed = (self.lesson in (0, 1)
                   or (self.lesson == 3 and self.player_pos == self.gap_entry and self.rebuild_card_ready))
        if not allowed or index != 0:
            return False
        return super().select_card(index)

    def rotate_selected(self, times: int = 1) -> bool:
        if self.lesson not in (0, 1):
            return False
        return super().rotate_selected(times)

    def preview(self, pos):
        if self.lesson == 0 and pos == self.BUILD:
            return super().preview(pos)
        if self.lesson == 1 and pos == self.SEAL_BUILD:
            return super().preview(pos)
        if self.lesson == 3 and pos == self.gap_pos and self.player_pos == self.gap_entry:
            return super().preview(pos)
        return False, "tutorial_step"

    def geometry_preview(self, pos):
        if self.lesson == 0 and pos == self.BUILD:
            return super().geometry_preview(pos)
        if self.lesson == 1 and pos == self.SEAL_BUILD:
            return super().geometry_preview(pos)
        if self.lesson == 3 and pos == self.gap_pos and self.player_pos == self.gap_entry:
            return super().geometry_preview(pos)
        return False, "tutorial_step"

    def planning_cells(self):
        if self.lesson == 0:
            return super().planning_cells() & {self.BUILD}
        if self.lesson == 3 and self.player_pos == self.gap_entry:
            return super().planning_cells() & {self.gap_pos}
        return set()

    def legal_cells(self):
        if self.lesson == 0:
            return super().legal_cells() & {self.BUILD}
        if self.lesson == 3 and self.player_pos == self.gap_entry:
            return super().legal_cells() & {self.gap_pos}
        return set()

    def preview_with_seal(self, pos, direction):
        if self.lesson != 1 or pos != self.SEAL_BUILD:
            return False, "tutorial_step"
        return super().preview_with_seal(pos, direction)

    def geometry_preview_with_seal(self, pos, direction):
        if self.lesson != 1 or pos != self.SEAL_BUILD:
            return False, "tutorial_step"
        return super().geometry_preview_with_seal(pos, direction)

    def legal_cells_with_seal(self, direction):
        return super().legal_cells_with_seal(direction) & {self.SEAL_BUILD} if self.lesson == 1 else set()

    def planning_cells_with_seal(self, direction):
        return super().planning_cells_with_seal(direction) & {self.SEAL_BUILD} if self.lesson == 1 else set()

    def place(self, pos):
        if self.lesson == 0 and pos == self.BUILD:
            result = super().place(pos)
            if result[0]:
                self.lesson = 1
                self._set_card_pool("t_junction", "danger")
                self.draw_result = replace(self.draw_result, cards=(), legal_placements=())
                self._refresh_draw()
            return result
        if self.lesson == 3 and pos == self.gap_pos and self.player_pos == self.gap_entry:
            result = super().place(pos)
            if result[0]:
                self.lesson = 4
            return result
        return False, "tutorial_step"

    def place_with_seal(self, pos, direction):
        if self.lesson != 1 or pos != self.SEAL_BUILD or not self._valid_seal_direction(direction):
            return False, "tutorial_step"
        result = super().place_with_seal(pos, direction)
        if result[0]:
            self.lesson = 2
            self._set_card_pool("straight", "neutral")
            self.draw_result = replace(self.draw_result, cards=(), legal_placements=())
            self._refresh_draw()
        return result

    def movement_preview(self, pos):
        if self.lesson < 2 or self.lesson >= self.FINAL_LESSON:
            return False, "tutorial_step"
        if self.lesson == 3 and self.player_pos == self.gap_entry and pos == self.gap_pos:
            return False, "tutorial_step"
        return super().movement_preview(pos)

    def move(self, pos):
        result = super().move(pos)
        if result[0]:
            if self.lesson == 2 and self.treasure_taken:
                self.lesson = 3
            elif self.status == GameStatus.WON:
                self.lesson = self.FINAL_LESSON
        return result

    def tool_budget(self, name: str) -> tuple[bool, str]:
        if name == "door_seal" and self.lesson == 1:
            return super().tool_budget(name)
        if name == "medkit":
            return super().tool_budget(name)
        return False, "tutorial_step"

    def medkit_preview(self) -> tuple[bool, str]:
        return super().medkit_preview()
