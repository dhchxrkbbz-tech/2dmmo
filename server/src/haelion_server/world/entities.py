from collections import deque
from dataclasses import dataclass, field
from typing import Any

PLAYER_RADIUS = 0.4
MOB_RADIUS = 0.5
INPUT_QUEUE_MAX = 3

Sig = tuple[tuple[float, float], float, int, int, str]


@dataclass
class Entity:
    id: int
    kind: str
    proto: str
    x: float
    z: float
    yaw: float
    hp: int
    hp_max: int
    state: str = "idle"
    sig: Sig = ((0.0, 0.0), 0.0, 0, 0, "idle")
    level: int = 1
    atk: float = 0.0
    defense: float = 0.0
    crit: float = 0.0
    stun_until: int = 0
    iframe_until: int = 0
    cast: Any = None
    dodge: Any = None
    spawn: Any = None
    next_attack: int = 0
    home: tuple[float, float] = (0.0, 0.0)
    ai: str = "idle"
    target: int = 0
    threat: dict[int, float] = field(default_factory=dict)
    wander_to: tuple[float, float] | None = None
    wait_until: int = 0

    @property
    def radius(self) -> float:
        return PLAYER_RADIUS if self.kind == "player" else MOB_RADIUS

    def refresh_sig(self) -> None:
        self.sig = ((round(self.x, 2), round(self.z, 2)), round(self.yaw, 3), self.hp, self.hp_max, self.state)


@dataclass
class Player(Entity):
    session: Any = None
    char_id: int = 0
    speed: float = 0.0
    inputs: deque = field(default_factory=lambda: deque(maxlen=INPUT_QUEUE_MAX))
    last_queued_seq: int = -1
    ack: int = 0
    sent_ack: int | None = None
    window_start: float = 0.0
    window_count: int = 0
    known: dict[int, Sig] = field(default_factory=dict)
    atk_speed: float = 1.0
    cd: dict[str, int] = field(default_factory=dict)
    xp: int = 0
    free_points: int = 0
    alloc: dict[str, int] = field(default_factory=lambda: {"str": 0, "dex": 0, "int": 0, "vit": 0})
    last_city: str = "start"
    saved_sig: tuple | None = None
    dodge_used: list[int] = field(default_factory=list)
