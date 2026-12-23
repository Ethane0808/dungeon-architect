"""A treasure-and-extraction prototype on top of the unchanged exploration rules."""

from engine.events import EventNotification
from engine.messages import Message
from engine.placement import connected_neighbors
from engine.mvp import GameStatus, MvpSession
from engine.navigation import shortest_path


COLLAPSE_LOSS_REASON = "The ruins collapsed before you escaped with the treasure."


class ExpeditionSession(MvpSession):
    treasure_mode = True

    def __init__(self, *args, minimum_escape_actions=10, escape_margin=4, **kwargs):
        if type(minimum_escape_actions) is not int or minimum_escape_actions < 1:
            raise ValueError("minimum_escape_actions must be a positive integer")
        if type(escape_margin) is not int or escape_margin < 0:
            raise ValueError("escape_margin must be a nonnegative integer")
        self.minimum_escape_actions = minimum_escape_actions
        self.escape_margin = escape_margin
        super().__init__(*args, **kwargs)

    def restart(self):
        self.fallen = frozenset()
        self.bridge_underfoot = None
        self.collapse_number = 0
        self.last_collapse = ()
        self.unstable = ()
        self.treasure_taken = False
        self.escape_actions_left = None
        self.escape_actions_total = None
        self.escape_actions_used = 0
        self.escape_guard_pause = 0
        super().restart()
        self.objective_message = "Activate the altars, recover the treasure and return to the entrance."

    @property
    def escape_route(self):
        return shortest_path(self.board, self.player_pos, self.level.start.pos)

    @property
    def collapse_progress(self):
        if not self.escape_actions_total:
            return 0
        return self.escape_actions_used / self.escape_actions_total

    def _check_objective(self, pos):
        if not self.treasure_taken and pos == self.level.core.pos and self.core_unlocked:
            self.treasure_taken = True
            route = self.escape_route
            distance = len(route) - 1 if route is not None else 0
            self.escape_actions_total = max(self.minimum_escape_actions, distance + self.escape_margin)
            self.escape_actions_left = self.escape_actions_total
            self._collapse(self._nearby_targets()[:2])
            self.unstable = self._nearby_targets()[:2]
            self.current_event = EventNotification(
                pos, "treasure", "Treasure recovered! The ruins are collapsing. Return to the entrance.", 0, 0)
            self._escape_message()
        elif self.treasure_taken and pos == self.level.start.pos:
            self.status = GameStatus.WON
            self.objective_message = "You escaped with the treasure!"

    def _escape_message(self):
        self.objective_message = Message(
            "Carry the treasure to {exit}. {actions} actions remain.",
            exit=f"{chr(65 + self.level.start.pos[1])}{self.level.start.pos[0] + 1}",
            actions=self.escape_actions_left)

    def _nearby_targets(self):
        protected = set(self.escape_route or ())
        protected.update(room.pos for room in (*self.level.altars, self.level.core, self.level.start))
        protected.update((self.player_pos, self.guard_pos, self.guard_next))
        protected.update(self.fallen)
        if self.guard_pos is not None:
            protected.update(self._guard_route(self.guard_pos))
        row, col = self.player_pos
        choices = []
        for r, tiles in enumerate(self.board):
            for c, tile in enumerate(tiles):
                distance = abs(r - row) + abs(c - col)
                if (r, c) in protected or distance > 3 or (tile and not tile.can_traverse()):
                    continue
                choices.append((distance, tile is None, (r, c)))
        return tuple(pos for _, _, pos in sorted(choices))

    def _collapse(self, targets):
        if not targets:
            return
        for r, c in targets:
            self.board[r][c] = None  # Empty for card geometry; fallen records the underlying pit.
        self.fallen = self.fallen.union(targets)
        self.last_collapse = tuple(targets)
        self.collapse_number += 1

    def _spend_escape_action(self):
        if not self.treasure_taken or self.escape_actions_left is None:
            return
        self.escape_actions_used += 1
        self.escape_actions_left = max(0, self.escape_actions_left - 1)
        if self.status != GameStatus.PLAYING:
            return  # Arriving at the exit on the final action wins; HP loss keeps priority.
        if self.escape_actions_left == 0:
            self.status = GameStatus.LOST
            self.loss_reason = COLLAPSE_LOSS_REASON
            self.objective_message = COLLAPSE_LOSS_REASON
        else:
            if self.escape_actions_used % 2 == 0:
                # The player and guard may have moved onto the forecast since it was drawn.
                eligible = set(self._nearby_targets())
                targets = tuple(pos for pos in self.unstable if pos in eligible)
                self._collapse(targets)
                self.unstable = self._nearby_targets()[:2]
                if targets:
                    self._refresh_draw()
            self._escape_message()

    def _finish_entry(self, pos, previous_event):
        was_escaping = self.treasure_taken
        old_bridge = self.bridge_underfoot
        self.bridge_underfoot = pos if pos in self.fallen else None
        if old_bridge is not None and old_bridge != pos:
            if self.guard_pos == old_bridge:
                exits = list(connected_neighbors(self.board, old_bridge))
                self.guard_pos = next((p for p in exits if p != pos), pos)
                self.guard_next = None
            self._collapse((old_bridge,))
            if self.guard_next == old_bridge:
                self.guard_next = None
        super()._finish_entry(pos, previous_event)
        if was_escaping:
            self._spend_escape_action()
            if old_bridge is not None and old_bridge not in self.last_collapse:
                self.last_collapse = (old_bridge, *self.last_collapse)

    def _update_guard(self, previous_event):
        if not self.treasure_taken:
            return super()._update_guard(previous_event)
        if self.escape_guard_pause and self.guard_pos != self.player_pos:
            self.escape_guard_pause -= 1
            route = self._guard_route(self.guard_pos) if self.guard_pos is not None else []
            self.guard_next = route[1] if len(route) > 1 else None
            return
        hp_before = self.resources.hp
        super()._update_guard(previous_event)
        if self.resources.hp < hp_before:
            # Knock the guard back toward the vault, away from the extraction point.
            route = shortest_path(self.board, self.player_pos, self.level.core.pos)
            if route and len(route) > 1:
                self.guard_pos = route[min(2, len(route) - 1)]
            else:
                self.guard_pos = next(connected_neighbors(self.board, self.player_pos), self.player_pos)
            self.guard_next = None
            self.escape_guard_pause = 1

    def chisel(self, source, target):
        result = super().chisel(source, target)
        if result[0]:
            self._spend_escape_action()
        return result

    def use_medkit(self):
        result = super().use_medkit()
        if result[0]:
            self._spend_escape_action()
        return result

    def open_trapped_cache(self):
        success = super().open_trapped_cache()
        if success:
            self._spend_escape_action()
        return success

    def choose_encounter(self, option, *, block_elapsed_ms=None):
        success = super().choose_encounter(option, block_elapsed_ms=block_elapsed_ms)
        if success:
            self._spend_escape_action()
        return success
