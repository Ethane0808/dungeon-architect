"""Optional persistent lifetime records, independent of pygame and game RNG."""

from dataclasses import dataclass, replace
import json
from pathlib import Path


def _nonneg_int(value, default: int = 0) -> int:
    return value if type(value) is int and value >= 0 else default


@dataclass(frozen=True)
class GameRecords:
    """Best milestones across sessions; read-only in tests unless bound to disk."""

    expeditions_won: int = 0
    best_escape_left: int | None = None
    endless_best_floor: int = 0
    tutorial_completed: bool = False

    def record_expedition_win(self, actions_left: int | None = None) -> tuple["GameRecords", bool]:
        best = self.best_escape_left
        new_best = False
        if type(actions_left) is int and actions_left >= 0 and (best is None or actions_left > best):
            best = actions_left
            new_best = True
        return replace(self, expeditions_won=self.expeditions_won + 1, best_escape_left=best), new_best

    def record_endless_progress(self, completed_floors: int) -> tuple["GameRecords", bool]:
        if type(completed_floors) is not int or completed_floors <= self.endless_best_floor:
            return self, False
        return replace(self, endless_best_floor=completed_floors), True

    def record_tutorial_win(self) -> "GameRecords":
        return self if self.tutorial_completed else replace(self, tutorial_completed=True)

    @classmethod
    def from_mapping(cls, data: object) -> "GameRecords":
        if not isinstance(data, dict):
            return cls()
        best_escape = data.get("best_escape_left")
        if type(best_escape) is not int or best_escape < 0:
            best_escape = None
        return cls(
            expeditions_won=_nonneg_int(data.get("expeditions_won"), 0),
            best_escape_left=best_escape,
            endless_best_floor=_nonneg_int(data.get("endless_best_floor"), 0),
            tutorial_completed=data.get("tutorial_completed") is True,
        )


def load_records(path: str | Path) -> GameRecords:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return GameRecords()
    return GameRecords.from_mapping(data)


def save_records(path: str | Path, records: GameRecords) -> bool:
    payload = {
        "expeditions_won": records.expeditions_won,
        "best_escape_left": records.best_escape_left,
        "endless_best_floor": records.endless_best_floor,
        "tutorial_completed": records.tutorial_completed,
    }
    try:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return True
    except OSError:
        return False
