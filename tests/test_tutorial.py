import pygame
from copy import deepcopy
from unittest.mock import patch

from engine.expedition import ExpeditionSession
from engine.tutorial import TutorialSession
from tests.test_mvp_ui import screen, key, click, reveal_end_panel
from ui.app import GameApp, QUAKE_MS
from ui.locales import translate
from ui.screens import TUTORIAL_RECT, TUTORIAL_SKIP_RECT, TUTORIAL_START_RECT, TUTORIAL_REPLAY_RECT, cell_rect


def _complete_build_and_seal(app: GameApp, screen=None, *, use_q_for_seal: bool = False):
    game = app.session
    key(app, pygame.K_1)
    key(app, pygame.K_r)
    if screen is not None:
        app.draw(screen)
    click(app, cell_rect(game.BUILD).center)
    assert game.lesson == 1 and game.player_pos == game.BUILD
    assert game.current_event.category == "supply" and game.current_event.supplies_delta == 1
    assert game.resources.supplies == 3

    key(app, pygame.K_1)
    if use_q_for_seal:
        key(app, pygame.K_q)  # (T, T, F, T): stray N door faces vine spire (2, 2)
        assert not game.preview(game.SEAL_BUILD)[0]
        assert "edge_mismatch" in game.preview(game.SEAL_BUILD)[1]
        key(app, pygame.K_f)  # cycles straight to N (0)
        assert app.seal_direction == 0
    else:
        key(app, pygame.K_r)  # (F, T, T, T): stray S door faces vine spire (4, 2)
        assert not game.preview(game.SEAL_BUILD)[0]
        assert "edge_mismatch" in game.preview(game.SEAL_BUILD)[1]
        key(app, pygame.K_f)
        if screen is not None:
            app.draw(screen)
        key(app, pygame.K_f)  # E (1) -> S (2)
        assert app.seal_direction == 2
    if screen is not None:
        app.hovered_pos = game.SEAL_BUILD
        app.draw(screen)
    click(app, cell_rect(game.SEAL_BUILD).center)


def test_tutorial_completes_real_expedition_loop_and_preserves_run(screen):
    original = ExpeditionSession(159)
    app = GameApp(original)
    original_snapshot = (deepcopy(original.board), original.player_pos, original.draw_result,
                         original.resources, original.build_turn, original.rng.getstate())

    app.open_lobby()
    click(app, TUTORIAL_RECT.center)
    game = app.session
    assert isinstance(game, TutorialSession)
    assert game.lesson == 0 and not game.place(game.BUILD)[0]

    _complete_build_and_seal(app, screen)
    assert game.lesson == 2 and game.player_pos == game.SEAL_BUILD
    assert game.tool_uses["door_seal"] == 1
    assert game.current_event.category == "danger" and game.current_event.hp_delta == -1
    assert game.guard_pos is not None and game.guard_wake_reason == "altar"

    # Light both altars and grab the treasure from the vault.
    key(app, pygame.K_RIGHT)
    assert game.player_pos == game.ALTAR_A and "altar_a" in game.activated_altars
    key(app, pygame.K_RIGHT)
    assert game.player_pos == game.ALTAR_B and game.core_unlocked
    key(app, pygame.K_RIGHT)
    assert game.player_pos == game.VAULT and game.treasure_taken and game.lesson == 3
    assert game.rebuild_site == game.BUILD and game.BUILD in game.fallen

    # Escape left: guard hits on E4, knocks back to F4, and pauses.
    hp_before_guard = game.resources.hp
    key(app, pygame.K_LEFT)
    assert game.player_pos == game.ALTAR_B and game.resources.hp == hp_before_guard - 1
    assert game.guard_pos == game.VAULT and game.escape_guard_pause == 1
    key(app, pygame.K_LEFT)
    assert game.player_pos == game.ALTAR_A
    key(app, pygame.K_LEFT)
    assert game.player_pos == game.SEAL_BUILD and game.rebuild_card_ready

    # Patch the collapsed pit at B4 using the pre-rotated quiet card 1.
    key(app, pygame.K_1)
    click(app, cell_rect(game.BUILD).center)
    assert game.lesson == 4 and game.player_pos == game.BUILD
    assert game.BUILD not in game.fallen and game.rebuild_site is None

    # Reach EXIT A4 before escape actions run out.
    key(app, pygame.K_LEFT)
    assert game.status == "WON" and game.completed and game.treasure_taken
    assert game.player_pos == game.level.start.pos and game.escape_actions_left > 0
    app.draw(screen)

    click(app, TUTORIAL_REPLAY_RECT.center)
    assert isinstance(app.session, TutorialSession) and app.session.lesson == 0
    assert not app.session.treasure_taken and app.session.guard_pos is None
    assert app.expedition_session is original

    key(app, pygame.K_n)
    assert app.session.lesson == 0 and app.session.status == "PLAYING"
    key(app, pygame.K_l)
    assert app.in_lobby and app.session is original
    assert (original.board, original.player_pos, original.draw_result, original.resources,
            original.build_turn, original.rng.getstate()) == original_snapshot

    key(app, pygame.K_t)
    assert isinstance(app.session, TutorialSession)
    click(app, TUTORIAL_SKIP_RECT.center)
    assert app.session is original and not app.in_lobby


def test_tutorial_seal_works_from_either_orientation_and_invalid_inputs_safe(screen):
    app = GameApp(TutorialSession())
    game = app.session
    key(app, pygame.K_2)
    key(app, pygame.K_r)
    assert game.lesson == 0 and game.selected_index is None
    _complete_build_and_seal(app, screen, use_q_for_seal=True)
    assert game.lesson == 2 and game.player_pos == game.SEAL_BUILD
    assert not game.board[3][2].doors[0] and not game.board[3][2].doors[2]


def test_tutorial_allows_optional_medkit_when_hurt_without_softlock(screen, monkeypatch):
    now = 1000
    monkeypatch.setattr(pygame.time, "get_ticks", lambda: now)
    app = GameApp(TutorialSession())
    game = app.session
    _complete_build_and_seal(app, screen)
    assert game.resources.hp == 4 and game.resources.supplies == 2
    key(app, pygame.K_m)
    assert game.resources.hp == 5 and game.resources.supplies == 0
    for code in (pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_RIGHT):
        now += QUAKE_MS + 10
        key(app, code)
    for code in (pygame.K_LEFT, pygame.K_LEFT, pygame.K_LEFT):
        now += QUAKE_MS + 10
        key(app, code)
    now += QUAKE_MS + 10
    key(app, pygame.K_1)
    click(app, cell_rect(game.BUILD).center)
    now += QUAKE_MS + 10
    key(app, pygame.K_LEFT)
    assert game.completed


def test_tutorial_guard_defeat_and_restart(screen, monkeypatch):
    app = GameApp(TutorialSession())
    game = app.session
    _complete_build_and_seal(app, screen)
    for _ in range(25):
        if game.status == "LOST":
            break
        key(app, pygame.K_LEFT if game.player_pos == game.SEAL_BUILD else pygame.K_RIGHT)
    assert game.status == "LOST"
    reveal_end_panel(app, screen, monkeypatch)
    with patch.object(app.renderer, "text", wraps=app.renderer.text) as rendered:
        app.draw(screen)
    assert "DEFEAT" in [call.args[1] for call in rendered.call_args_list]
    key(app, pygame.K_n)
    assert game.lesson == 0 and game.guard_pos is None and not game.treasure_taken


def test_tutorial_translations_complete_and_not_truncated(screen):
    app = GameApp(TutorialSession())
    app.renderer.toggle_language()
    english_samples = [
        "Learn to play", "Skip Tutorial", "You're ready to build your dungeon!",
        "Start Adventure  [Enter]", "Replay Tutorial  [T]",
        "Also in real runs: [C] Chisel, [M] Medkit, [G] Plan, and [H] Guide.",
        "Build your first room.", "Seal a stray door, then build.",
        "Light altars & take the treasure.", "Patch the collapsed gap.",
        "Escape to EXIT A4.", "1 → R → click B4.", "1 → R → F → click C4.",
        "Walk right (→ / D).", "1 → click pit B4.", "Walk left to C4.", "Walk left (← / A).",
        "Pick card 1 to start building.",
        "Press R to turn the doorway toward A4.",
        "Click green B4 to build and collect supplies.",
        "Supplies +1! Pick card 1 for C4.",
        "Vine spires block N/S. Rotate with R to line up E/W.",
        "Press F to seal the door facing the vines, then build C4.",
        "Dart trap (-1 HP) woke the guard. Walk right to Altar A1.",
        "A1 lit (+1 supply). Walk right to Altar A2 to unseal the vault.",
        "Vault unlocked! Step into F4 to grab the treasure.",
        "Guard hit and knocked back! Head left to patch the pit.",
        "Treasure taken! B4 collapsed — head left to C4 to patch it.",
        "Card 1 is a quiet rebuild room. Select card 1.",
        "Click the green pit at B4 to rebuild the path.",
        "Path restored! Reach EXIT A4 before actions run out.",
        "You escaped with the treasure! You're ready for a real expedition.",
    ]
    for text in english_samples:
        assert translate(text, "zh-TW") != text, f"Missing zh-TW translation for: {text}"

    # Render every active stage + completion in Chinese and check zero truncation.
    for step in range(5):
        app.session.lesson = step
        with patch.object(app.renderer, "text", wraps=app.renderer.text) as rendered:
            app.renderer.tutorial(screen, app.session)
        lines = [call.args[1] for call in rendered.call_args_list]
        assert not any("..." in line for line in lines), f"Truncated text on lesson {step}: {lines}"
    app.session.lesson = app.session.FINAL_LESSON
    app.session.status = "WON"
    app.renderer.tutorial(screen, app.session)
    assert TUTORIAL_START_RECT.right < screen.get_width()


def test_tutorial_landmarks_use_game_art_with_tutorial_doorways(screen):
    renderer = GameApp(TutorialSession()).renderer
    horizontal = (False, True, False, True)
    core_door = (False, False, False, True)
    for name, source_doors, doors in (
        ("altar_a-idle", (False, False, True, True), horizontal),
        ("altar_a-activated", (False, False, True, True), horizontal),
        ("altar_b-idle", (True, False, False, True), horizontal),
        ("altar_b-activated", (True, False, False, True), horizontal),
        ("core-locked", (True, False, True, True), core_door),
        ("core-unlocked", (True, False, True, True), core_door),
    ):
        actual = renderer.room_tiles[name, doors]
        source = renderer.room_tiles[name, source_doors]
        corridor = renderer.room_tiles[doors]
        assert actual.get_at((38, 38)) == source.get_at((38, 38))
        for edge in ((38, 2), (73, 38), (38, 73), (2, 38)):
            assert actual.get_at(edge) == corridor.get_at(edge)


def test_context_tips_appear_once_and_expire_without_changing_game(screen):
    app = GameApp(ExpeditionSession(159))
    before = (deepcopy(app.session.board), app.session.rng.getstate(), app.session.resources)
    with patch.object(pygame.time, "get_ticks", return_value=1000):
        app.show_tip("guard", "The guard moves whenever you move or build.")
        assert app.context_tip is not None
        app.show_tip("guard", "Different message")
        assert app.context_tip == "The guard moves whenever you move or build."
    with patch.object(pygame.time, "get_ticks", return_value=5001):
        app.draw(screen)
    assert app.context_tip is None
    assert (app.session.board, app.session.rng.getstate(), app.session.resources) == before
    app.restart()
    assert not app.seen_tips


def test_completion_start_adventure_uses_existing_run(screen):
    original = ExpeditionSession(159)
    app = GameApp(original)
    app.start_tutorial()
    app.session.lesson = app.session.FINAL_LESSON
    app.session.status = "WON"
    click(app, TUTORIAL_START_RECT.center)
    assert app.session is original and not app.in_lobby
