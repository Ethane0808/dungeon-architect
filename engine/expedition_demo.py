"""Replay an ordinary treasure expedition through public gameplay actions."""

import json
from pathlib import Path

from engine.expedition import ExpeditionSession
from engine.mvp import GameStatus


DEFAULT_DEMO_PATH = Path(__file__).resolve().parents[1] / "data" / "expedition_demo.json"


def replay_demo(path=DEFAULT_DEMO_PATH):
    demo = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    session = ExpeditionSession(seed=demo["seed"])
    steps = []
    for number, action in enumerate(demo["actions"], 1):
        pos = tuple(action["pos"])
        label = f"{chr(65 + pos[1])}{pos[0] + 1}"
        if action["action"] == "build":
            card, turns = action["card"], action["turns"]
            if not session.select_card(card - 1) or not session.rotate_selected(turns):
                raise ValueError(f"Demo step {number}: card selection or rotation failed")
            ok, reason = session.place(pos)
            instruction = f"Build {label}: card {card}, rotate R {turns} time(s)."
        elif action["action"] == "move":
            ok, reason = session.move(pos)
            instruction = f"Walk to {label}."
        else:
            raise ValueError(f"Demo step {number}: unknown action")
        if not ok:
            raise ValueError(f"Demo step {number} failed: {reason}")
        if session.treasure_taken:
            instruction += f" [escape actions left: {session.escape_actions_left}]"
        steps.append(instruction)
    if not (session.status == GameStatus.WON and session.treasure_taken
            and session.player_pos == session.level.start.pos):
        raise ValueError("The recorded expedition did not escape with the treasure")
    return session, steps


def main():
    session, steps = replay_demo()
    print(f"Treasure expedition: seed {session.seed}")
    for number, instruction in enumerate(steps, 1):
        print(f"{number:2d}. {instruction}")
    print(f"WON: treasure escaped; {session.escape_actions_used} escape actions; "
          f"{session.escape_actions_left} remaining; HP {session.resources.hp}/{session.resources.hp_max}")
    print("Only this recorded seed and action sequence are verified here.")


if __name__ == "__main__":
    main()
