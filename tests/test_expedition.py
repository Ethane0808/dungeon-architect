"""Treasure extraction, action costs and compatibility with the exploration rules."""

from copy import deepcopy
from dataclasses import replace
import json

import pytest

from engine.demo import DEFAULT_DEMO_PATH as CLASSIC_DEMO, replay_demo as replay_classic
from engine.endless import EndlessRun
from engine.expedition import COLLAPSE_LOSS_REASON, ExpeditionSession
from engine.expedition_demo import replay_demo
from engine.level import LevelConfig, SpecialRoom, load_level_config
from engine.models import Tile
from engine.mvp import GameStatus, MvpSession
from engine.resources import Resources
from tests.test_mvp import cross_config


def chain_level():
    return LevelConfig(
        SpecialRoom("start", (3, 0), (False, True, False, False)),
        (SpecialRoom("altar_a", (3, 1), (False, True, False, True)),
         SpecialRoom("altar_b", (3, 2), (False, True, False, True))),
        SpecialRoom("core", (3, 3), (False, False, False, True)))


def take_treasure(**kwargs):
    game = ExpeditionSession(seed=159, level=chain_level(), resources=Resources(9, 9, 5, 5), **kwargs)
    for col in (1, 2, 3):
        assert game.move((3, col))[0]
    assert game.treasure_taken and game.status == GameStatus.PLAYING
    return game


def snapshot(game):
    values = {key: value for key, value in vars(game).items() if key != "rng"}
    return deepcopy(values), game.rng.getstate()


def staged_escape():
    """An open build site with escape state, for isolated tool-cost tests."""
    level = replace(load_level_config(), rubble_count=0, spring_count=0, guard_build_limit=99)
    game = ExpeditionSession(seed=42, config=cross_config(), level=level,
                             resources=Resources(4, 6, 5, 5))
    assert game.select_card(0) and game.place((3, 1))[0]
    game.treasure_taken = True
    game.escape_actions_left = game.escape_actions_total = 18
    return game


@pytest.mark.parametrize("kwargs", [{"minimum_escape_actions": 0}, {"minimum_escape_actions": True},
                                   {"escape_margin": -1}, {"escape_margin": 1.5}])
def test_invalid_escape_settings(kwargs):
    with pytest.raises(ValueError):
        ExpeditionSession(**kwargs)


@pytest.mark.parametrize("guard_acted", [False, True])
def test_normal_expedition_special_pool(guard_acted):
    kinds = set()
    level = replace(load_level_config(), rubble_count=0, spring_count=0)
    for seed in range(40):
        game = ExpeditionSession(seed=seed, config=cross_config("relic"), level=level)
        game.guard_has_acted = guard_acted
        assert game.select_card(0) and game.place((3, 1))[0]
        kinds.add(game.board[3][1].event_icon)
    expected = {"casino", "monster", "relic"}
    assert kinds == (expected | {"fog"} if guard_acted else expected)


def test_exploration_matches_classic_until_treasure_pickup():
    expedition = ExpeditionSession(seed=159)
    classic = MvpSession(seed=159, special_weights=expedition.special_weights)
    actions = json.loads(CLASSIC_DEMO.read_text(encoding="utf-8-sig"))["actions"]
    for number, action in enumerate(actions):
        for game in (classic, expedition):
            if action["action"] == "build":
                assert game.select_card(action["card"] - 1)
                assert game.rotate_selected(action["turns"])
            assert getattr(game, "place" if action["action"] == "build" else "move")(tuple(action["pos"]))[0]
        if number < len(actions) - 1:
            state, rng = snapshot(classic)
            other, other_rng = snapshot(expedition)
            state.pop("objective_message")
            other.pop("objective_message")
            assert all(other[key] == value for key, value in state.items())
            assert rng == other_rng
            assert not expedition.treasure_taken and expedition.escape_actions_left is None
    assert classic.status == GameStatus.WON
    assert expedition.status == GameStatus.PLAYING and expedition.treasure_taken
    assert expedition.escape_actions_left == 9 and expedition.escape_actions_used == 0
    assert expedition.current_event.category == "treasure"
    assert expedition.escape_route is None
    assert expedition.rebuild_site in expedition.fallen
    assert set(expedition.escape_trail) & expedition.fallen == {expedition.rebuild_site}
    assert set(expedition.escape_trail).isdisjoint(expedition.unstable)


@pytest.mark.parametrize("lanes", [(3,), (2, 3), (2, 3, 4)])
def test_parallel_paths_need_one_rebuild_and_the_first_card_fits(lanes):
    level = replace(load_level_config(), rubble_count=0, spring_count=0)
    game = ExpeditionSession(seed=159, level=level, minimum_escape_actions=1, escape_margin=0)
    game.activated_altars = frozenset(room.kind for room in level.altars)
    game.board[3][6] = replace(game.board[3][6], special_state="unlocked")
    for row in lanes:
        for col in range(1, 6):
            game.board[row][col] = Tile("straight", (False, True, False, True), event_resolved=True)
        if row != 3:
            for col in (0, 6):
                game.board[row][col] = Tile("corner", (row == 4, col == 0, row == 2, col == 6),
                                            event_resolved=True)
    game.player_pos = (3, 5)
    assert game.move(level.core.pos)[0]
    assert game.escape_route is None and len(game.fallen) == 4
    trail = game.escape_trail
    gap = game.rebuild_site
    assert set(trail) & game.fallen == {gap}
    for pos in trail[1:]:
        if pos == gap:
            assert not game.movement_preview(pos)[0]
            assert game.rebuild_card_ready and game.select_card(0)
            assert game.selected_card.event_category == "neutral"
            assert game.place(pos)[0]
            assert pos not in game.fallen and game.rebuild_site is None
            assert not game.rebuild_card_ready
        else:
            assert game.move(pos)[0]
    assert game.status == GameStatus.WON and game.escape_actions_left == 0
    assert game.build_turn == 1 and game.board[gap[0]][gap[1]] is not None
    game.restart()
    assert game.rebuild_site is None and not game.rebuild_card_ready


def test_returning_without_treasure_does_not_win():
    game = ExpeditionSession(level=chain_level())
    assert game.move((3, 1))[0] and game.move((3, 0))[0]
    assert game.status == GameStatus.PLAYING and not game.treasure_taken


def test_pickup_and_warned_waves_clear_build_sites_beside_a_walkable_route():
    game = take_treasure()
    first = game.fallen
    forecast = set(game.unstable)
    assert len(first) == 4 and len(forecast) == 3 and not first.intersection(forecast)
    for r, c in first:
        assert abs(r - 3) + abs(c - 3) <= 2
        assert game.board[r][c] is None and not game.movement_preview((r, c))[0]
    assert game.move(game.escape_route[1])[0] and game.fallen == first
    assert game.move(game.escape_route[1])[0]
    assert game.fallen > first and game.fallen - first <= forecast
    assert game.escape_route and game.fallen.isdisjoint(game.escape_route)
    assert game.move(game.escape_route[1])[0] and game.status == GameStatus.WON
    game.restart()
    assert not game.fallen and not game.unstable


@pytest.mark.parametrize("seal", [False, True])
def test_room_built_on_pit_survives_departure_and_can_be_revisited(seal):
    game = staged_escape()
    pit = (3, 2)
    game._collapse((pit,))
    assert game.select_card(0)
    result = game.place_with_seal(pit, 0) if seal else game.place(pit)
    assert result[0] and pit not in game.fallen
    assert not game.move((0, 0))[0] and game.board[3][2] is not None
    assert game.select_card(0) and game.place((3, 3))[0]
    assert game.board[3][2] is not None and game.move(pit)[0]


@pytest.mark.parametrize("warned", [False, True])
@pytest.mark.parametrize("hp", [1, 4])
def test_fall_returns_to_source_and_preserves_pit(warned, hp):
    game = staged_escape()
    source, pit = game.player_pos, (3, 2)
    if warned:
        game.board[3][2] = Tile("cross", (True,) * 4)
        game.unstable = (pit,)
        game.escape_actions_used = 1
    else:
        game._collapse((pit,))
    game.resources = replace(game.resources, hp=hp)
    actions = game.escape_actions_left
    assert game.move(pit) == (True, "pit_fall")
    assert game.player_pos == source and game.resources.hp == hp - 1
    assert game.escape_actions_left == actions - 1
    assert pit in game.fallen and game.board[3][2] is None
    assert game.current_event.hp_delta == -1
    assert (game.status == GameStatus.LOST) == (hp == 1)


def test_crack_collapses_if_player_stays_to_use_tool():
    game = staged_escape()
    source, target = game.player_pos, (3, 2)
    game.board[3][2] = Tile("cross", (True,) * 4)
    game.unstable = (target,)
    assert game.move(target)[0] and game.player_pos == target
    hp = game.resources.hp
    assert game.use_medkit()[0]
    assert game.resources.hp == hp and game.player_pos == source
    assert target in game.fallen and game.board[3][2] is None


def test_revisiting_vault_does_not_reset_countdown():
    game = take_treasure()
    assert game.move((3, 2))[0] and game.move((3, 3))[0]
    assert game.status == GameStatus.PLAYING and game.escape_actions_left == 7
    assert game.escape_actions_total == 9 and game.escape_actions_used == 2


def test_budget_scales_with_route_and_last_action_can_win():
    game = take_treasure(minimum_escape_actions=1, escape_margin=0)
    assert len(game.escape_route) - 1 == game.escape_actions_total == 3
    for col in (2, 1, 0):
        assert game.move((3, col))[0]
    assert game.status == GameStatus.WON and game.escape_actions_left == 0
    assert game.escape_actions_used == 3 and game.collapse_progress == 1
    assert game.player_pos == game.level.start.pos


def test_budget_is_frozen_at_pickup_and_margin_is_added():
    game = take_treasure(minimum_escape_actions=1, escape_margin=8)
    assert game.escape_actions_total == 11
    assert game.move((3, 2))[0]
    assert game.escape_actions_total == 11 and game.escape_actions_left == 10


def test_countdown_expires_with_specific_loss_and_terminal_actions_are_rejected():
    game = take_treasure(minimum_escape_actions=1, escape_margin=0)
    for col in (2, 3, 2):
        assert game.move((3, col))[0]
    assert game.resources.hp > 0 and game.status == GameStatus.LOST
    assert game.loss_reason == game.objective_message == COLLAPSE_LOSS_REASON
    before = snapshot(game)
    assert not game.move((3, 1))[0]
    assert not game.select_card(0) and not game.rotate_selected()
    assert not game.use_medkit()[0] and not game.open_trapped_cache()
    assert snapshot(game) == before


def test_guard_retreats_toward_vault_and_pauses_after_escape_hit():
    game = take_treasure()
    hp = game.resources.hp
    assert game.move((3, 2))[0]
    assert game.resources.hp == hp - 1
    assert game.guard_pos == game.level.core.pos and game.guard_next is None
    assert game.escape_guard_pause == 1
    assert game.move((3, 1))[0]
    assert game.guard_pos == game.level.core.pos and game.escape_guard_pause == 0
    assert game.guard_next == (3, 2)


def test_hp_death_takes_priority_over_exit_and_countdown():
    game = take_treasure()
    assert game.move((3, 2))[0] and game.move((3, 1))[0]
    game.resources = replace(game.resources, hp=1)
    game.guard_pos, game.guard_next = (3, 0), None
    game.escape_actions_left = 1
    assert game.move((3, 0))[0]
    assert game.status == GameStatus.LOST and game.loss_reason == "HP reached zero."


@pytest.mark.parametrize("seal", [False, True])
def test_build_and_sealed_build_spend_exactly_one_action(seal):
    game = staged_escape()
    assert game.select_card(0)
    result = game.place_with_seal((3, 2), 0) if seal else game.place((3, 2))
    assert result[0] and game.escape_actions_left == 17 and game.escape_actions_used == 1
    assert game.build_turn == 2
    assert game.tool_uses["door_seal"] == int(seal)


@pytest.mark.parametrize("action", ["medkit", "chisel", "cache", "encounter"])
def test_successful_tools_and_choices_count_once_and_failures_are_free(action):
    game = staged_escape()
    if action == "medkit":
        perform = lambda: game.use_medkit()[0]
    elif action == "chisel":
        game.board[2][1] = Tile("deadend", (True, False, False, False), event_resolved=True)
        game.board[3][1] = replace(game.board[3][1], doors=(False, True, True, True))
        perform = lambda: game.chisel((3, 1), (2, 1))[0]
    elif action == "cache":
        game.resources = replace(game.resources, supplies=2)
        game.board[3][1] = replace(game.board[3][1], trapped_cache=2)
        perform = game.open_trapped_cache
    else:
        game.board[3][1] = replace(game.board[3][1], event_icon="casino", special_state="casino_paid")
        perform = lambda: game.choose_encounter(0)
    assert perform()
    assert game.escape_actions_left == 17 and game.escape_actions_used == 1
    if action == "medkit":
        game.resources = replace(game.resources, hp=game.resources.hp_max)
    before = snapshot(game)
    assert not perform()
    assert snapshot(game) == before


def test_selection_rotation_and_all_previews_leave_time_and_rng_unchanged():
    game = staged_escape()
    assert game.select_card(0) and game.rotate_selected()
    before = snapshot(game)
    for _ in range(2):
        game.preview((3, 2))
        game.geometry_preview((3, 2))
        game.preview_with_seal((3, 2), 0)
        game.legal_cells()
        game.planning_cells()
        game.chisel_preview((3, 1), (2, 1))
        game.medkit_preview()
        assert not game.move((0, 0))[0]
        assert not game.place((0, 0))[0]
        assert not game.place_with_seal((0, 0), 0)[0]
    assert game.escape_route == ((3, 1), (3, 0))
    assert snapshot(game) == before


def test_restart_clears_all_escape_and_terminal_state():
    game = take_treasure(minimum_escape_actions=1, escape_margin=0)
    for col in (2, 3, 2):
        assert game.move((3, col))[0]
    game.restart()
    assert not game.treasure_taken and game.escape_actions_left is None
    assert game.escape_actions_total is None and game.escape_actions_used == 0
    assert game.escape_guard_pause == 0 and game.collapse_progress == 0
    assert game.status == GameStatus.PLAYING and game.loss_reason is None
    assert game.player_pos == game.level.start.pos


def test_public_replay_wins_and_preserves_classic_and_endless_core_goals():
    first, steps = replay_demo()
    second, other_steps = replay_demo()
    assert len(steps) == 28 and steps == other_steps and snapshot(first) == snapshot(second)
    assert first.status == GameStatus.WON and first.escape_actions_left == 3
    assert first.resources.hp == 2 and first.build_turn == 12
    classic, _ = replay_classic()
    assert classic.status == GameStatus.WON and classic.player_pos == classic.level.core.pos
    run = EndlessRun(ExpeditionSession(seed=159, level=chain_level()))
    assert type(run.session) is MvpSession
    for col in (1, 2, 3):
        assert run.session.move((3, col))[0]
    assert run.session.status == GameStatus.WON and run.can_advance
def test_build_on_forecast_cell_when_wave_is_due():
    game = staged_escape()
    target = (3, 2)
    game.unstable = (target,)
    game.escape_actions_used = 1
    assert game.select_card(0) and game.place(target)[0]
    assert game.player_pos == target and game.board[3][2] is not None
    assert target not in game.fallen and target not in game.unstable
