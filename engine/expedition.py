"""A treasure-and-extraction prototype on top of the unchanged exploration rules."""

from dataclasses import replace

from engine.cards import Card
from engine.directions import DIRECTIONS, neighbor_pos
from engine.events import EventNotification
from engine.models import Tile
from engine.messages import Message
from engine.placement import connected_neighbors
from engine.mvp import GameStatus, MvpSession
from engine.navigation import shortest_path


COLLAPSE_LOSS_REASON = "The ruins collapsed before you escaped with the treasure."


EXPEDITION_SPECIAL_WEIGHTS = (("casino", 1), ("fog", 1), ("monster", 1), ("relic", 1))


class ExpeditionSession(MvpSession):
    treasure_mode = True

    def __init__(self, *args, minimum_escape_actions=9, escape_margin=3,
                 special_weights=EXPEDITION_SPECIAL_WEIGHTS, **kwargs):
        if type(minimum_escape_actions) is not int or minimum_escape_actions < 1:
            raise ValueError("minimum_escape_actions must be a positive integer")
        if type(escape_margin) is not int or escape_margin < 0:
            raise ValueError("escape_margin must be a nonnegative integer")
        self.minimum_escape_actions = minimum_escape_actions
        self.escape_margin = escape_margin
        super().__init__(*args, special_weights=special_weights, **kwargs)

    def restart(self):
        self.fallen = frozenset()
        self.previous_room = None
        self.rebuild_site = None
        self.rebuild_card_ready = False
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
    def escape_trail(self):
        route = self.escape_route
        if route or self.rebuild_site is None:
            return route
        r, c = self.rebuild_site
        preview = self.board.copy()
        preview[r] = self.board[r].copy()
        # The pathfinder still requires a matching door on each adjoining room.
        preview[r][c] = Tile("preview", (True, True, True, True))
        return shortest_path(preview, self.player_pos, self.level.start.pos)

    def _refresh_draw(self):
        super()._refresh_draw()
        was_ready = self.rebuild_card_ready
        self.rebuild_card_ready = False
        if self.rebuild_site is not None and self.escape_route:
            self.rebuild_site = None  # A player-built detour already reconnects the exit.
        if self.rebuild_site is None or not self.draw_result.cards:
            return
        fit = min((p for p in self.draw_result.legal_placements if p.pos == self.rebuild_site),
                  key=lambda p: sum(p.doors), default=None)
        if fit is None:
            return
        self.rebuild_card_ready = True
        room = Card(fit.kind, fit.doors, "neutral")
        if not was_ready or self.draw_result.cards[0] != room:
            self.draw_result = replace(self.draw_result, cards=(room, *self.draw_result.cards[1:]))
            self.rotations[0] = 0

    def _return_gaps(self, route):
        """Break the walk home, keeping all but one room of the suggested route."""
        if not route:
            return ()
        board = [row.copy() for row in self.board]
        ordinary = {room.kind for room in self.config.room_types}

        def cut(path, budget, gaps):
            # Any remaining detour must lose at least one of its own rooms.
            middle = (len(path) - 1) / 2
            for index in sorted(range(1, len(path) - 1), key=lambda i: abs(i - middle)):
                pos = path[index]
                r, c = pos
                tile = board[r][c]
                if (tile.kind not in ordinary or pos in (self.guard_pos, self.guard_next)
                        or (gaps and pos in route)):
                    continue
                board[r][c] = None
                detour = shortest_path(board, self.player_pos, self.level.start.pos)
                result = (*gaps, pos)
                if detour:
                    result = cut(detour, budget - 1, result) if budget > 1 else ()
                board[r][c] = tile
                if result:
                    return result
            return ()

        for budget in (1, 2, 3):
            gaps = cut(route, budget, ())
            if gaps:
                return gaps
        return ()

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
            gaps = self._return_gaps(route)
            if gaps:
                self.rebuild_site = gaps[0]
            nearby = [p for p in self._nearby_targets() if p not in gaps]
            self._collapse((*gaps, *nearby[:4 - len(gaps)]))
            self.unstable = self._nearby_targets()[:3]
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
        protected = set(self.escape_trail or ())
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
            self.board[r][c] = None
            if self.guard_pos == (r, c):
                self.guard_pos = self.level.core.pos
                self.guard_next = None
            elif self.guard_next == (r, c):
                self.guard_next = None
        self.fallen = self.fallen.union(targets)
        self.last_collapse = tuple(targets)
        self.collapse_number += 1

    def _spend_escape_action(self, falling_pos=None, *, already_hurt=False):
        if not self.treasure_taken or self.escape_actions_left is None:
            return
        self.escape_actions_used += 1
        self.escape_actions_left = max(0, self.escape_actions_left - 1)
        if self.status == GameStatus.PLAYING and self.escape_actions_used % 2 == 0:
            occupied = self.player_pos
            if falling_pos is None and occupied in self.unstable and self.previous_room != occupied:
                previous = self.previous_room
                if previous is not None and self.board[previous[0]][previous[1]] is not None:
                    if already_hurt:
                        self.player_pos = previous
                    else:
                        self._fall_back(previous)
                    falling_pos = occupied
            eligible = set(self._nearby_targets())
            if falling_pos is not None:
                eligible.add(falling_pos)
            targets = tuple(pos for pos in self.unstable if pos in eligible)
            self._collapse(targets)
            self.unstable = self._nearby_targets()[:3]
            if targets and self.status == GameStatus.PLAYING:
                self._refresh_draw()
        elif falling_pos is not None:
            self._collapse((falling_pos,))
        if self.status != GameStatus.PLAYING:
            return
        if self.escape_actions_left == 0:
            self.status = GameStatus.LOST
            self.loss_reason = COLLAPSE_LOSS_REASON
            self.objective_message = COLLAPSE_LOSS_REASON
        else:
            self._escape_message()

    def move(self, pos):
        ok, reason = self.movement_preview(pos)
        source = self.player_pos
        tile = self.board[source[0]][source[1]]
        if reason == "no_room" and pos in self.fallen and any(
            opened and neighbor_pos(*source, side) == pos
            for side, opened in zip(DIRECTIONS, tile.doors)
        ):
            self._fall_back(source)
            self._spend_escape_action(already_hurt=True)
            return True, "pit_fall"
        if ok and pos in self.unstable and self.escape_actions_used % 2 == 1:
            # The floor gives way before room entry can award loot or move the guard.
            self._fall_back(source)
            self._spend_escape_action(falling_pos=pos)
            return True, "pit_fall"
        return super().move(pos)

    def _fall_back(self, source):
        self.player_pos = source
        self.resources = self.resources.apply(hp_delta=-1)
        self.current_event = EventNotification(
            source, "danger", "The floor gives way! You scramble back and lose 1 HP.", -1, 0)
        if self.resources.hp_depleted:
            self.status = GameStatus.LOST
            self.loss_reason = "HP reached zero."

    def _prepare_entry(self, tile, pos):
        self.previous_room = self.player_pos
        return super()._prepare_entry(tile, pos)

    def _finish_build(self, pos, previous):
        # A successful build supplies new flooring even on an advertised crack.
        self.unstable = tuple(cell for cell in self.unstable if cell != pos)
        super()._finish_build(pos, previous)

    def _finish_entry(self, pos, previous_event):
        was_escaping = self.treasure_taken
        if pos == self.rebuild_site:
            self.rebuild_site = None
            self.rebuild_card_ready = False
        self.fallen = self.fallen.difference((pos,))
        super()._finish_entry(pos, previous_event)
        if was_escaping:
            self._spend_escape_action()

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
