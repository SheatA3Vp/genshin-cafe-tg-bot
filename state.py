from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class BotState:
    subscribers: set[int] = field(default_factory=set)
    previous_slots: set[str] = field(default_factory=set)


class StateStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> BotState:
        if not self.path.exists():
            return BotState()

        with self.path.open("r", encoding="utf-8") as file:
            payload = json.load(file)

        return BotState(
            subscribers={int(user_id) for user_id in payload.get("subscribers", [])},
            previous_slots=set(payload.get("previous_slots", [])),
        )

    def save(self, state: BotState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as file:
            json.dump(
                {
                    "subscribers": sorted(state.subscribers),
                    "previous_slots": sorted(state.previous_slots),
                },
                file,
                ensure_ascii=False,
                indent=2,
            )
