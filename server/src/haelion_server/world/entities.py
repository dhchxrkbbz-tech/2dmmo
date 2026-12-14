import asyncio
from collections import deque
from dataclasses import dataclass, field
from typing import Any

PLAYER_RADIUS = 0.4
MOB_RADIUS = 0.5
INPUT_QUEUE_MAX = 3

Sig = tuple[tuple[float, float], float, int, int, str, tuple[tuple[str, str], ...], bool, float, float | None, int]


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
    sig: Sig = ((0.0, 0.0), 0.0, 0, 0, "idle", (), False, 0.0, None, 1)
    eq: tuple[tuple[str, str], ...] = ()
    level: int = 1
    atk: float = 0.0
    defense: float = 0.0
    crit: float = 0.0
    stun_until: int = 0
    iframe_until: int = 0
    jy: float = 0.0  # height above the floor while jumping (players only)
    deck: str | None = None  # decks.json surface the entity stands on (None: the terrain)
    fy: float = 0.0  # floor height: valid on a deck and while falling, else the terrain decides
    fall: Any = None  # [y, downward speed, from_y] while falling off a deck edge (players only)
    home_fy: float | None = None  # mobs: floor height of the spawn when it is on a deck (None: ground mob)
    cast: Any = None  # (resolve_tick, key, spec, dst id, locks movement): the swing / ability windup
    dodge: float = 0.0  # miss chance of a player (mobs: mobs.json / balance.dodge_stat)
    spawn: Any = None
    next_attack: int = 0
    home: tuple[float, float] = (0.0, 0.0)
    ai: str = "idle"
    target: int = 0
    threat: dict[int, float] = field(default_factory=dict)
    wander_to: tuple[float, float] | None = None
    wait_until: int = 0
    combat_tick: int = -10 ** 9
    fight_tick: int = -10 ** 9  # last tick the entity dealt or took damage or was targeted by a hostile cast (hp regen)
    cd: dict[str, int] = field(default_factory=dict)
    boss: bool = False
    abilities: tuple[str, ...] | None = None  # overrides the mob's ability list (boss phases)
    speed_mult: float = 1.0
    cd_mult: float = 1.0
    pvp: bool = False  # stands in a pvp zone (outside its safe spots) or fights in an arena
    duel_level: int = 0  # arena: the level the damage formula uses instead of the real one
    root_until: int = 0  # movement is ignored until this tick (action root, W-004)
    body_r: float = 0.0  # radius of the body that blocks other bodies (D-44); 0 = the default of its kind
    camp: Any = None  # camps.Camp that owns this mob (it is spawned and removed by the camp system, never respawned in place)
    elite: bool = False  # generated elite of a camp
    night: bool = False  # spawned by the night layer: its loot gets the night bonus
    name: str = ""  # elite mobs only (Player has its own)
    xp_mult: float = 1.0
    loot_mult: float = 1.0
    alert_at: int = 0  # heard combat noise: joins the fight at this tick (0 = nothing heard)
    alert_pid: int = 0  # the player whose fight it heard
    flee_until: int = 0  # wildlife: keeps running until this tick

    @property
    def radius(self) -> float:
        return PLAYER_RADIUS if self.kind == "player" else MOB_RADIUS

    @property
    def body(self) -> float:
        return self.body_r or self.radius

    def refresh_sig(self) -> None:
        """An unchanged signature keeps its identity: snapshots skip entities by `is` instead of comparing fields."""
        sig = ((round(self.x, 2), round(self.z, 2)), round(self.yaw, 3), self.hp, self.hp_max, self.state, self.eq, self.pvp,
               round(self.jy, 2), round(self.fy, 2) if self.deck is not None or self.fall is not None else None, self.level)
        if sig != self.sig:
            self.sig = sig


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
    xp: int = 0
    free_points: int = 0
    gold: int = 0
    bag: list = field(default_factory=list)
    equip: dict = field(default_factory=dict)
    alloc: dict[str, int] = field(default_factory=lambda: {"str": 0, "dex": 0, "int": 0, "vit": 0})
    last_city: str = "haelion"
    region: str = ""
    spot: Any = None  # zones.Spot at the last position check (None: not checked yet, or an instance)
    wzone: str = ""  # weather zone the client was last told about
    instance: str | None = None
    name: str = ""
    waypoints: set[str] = field(default_factory=set)
    quests: dict[str, dict] = field(default_factory=dict)
    quest_dirty: set[str] = field(default_factory=set)
    lockouts: dict[str, int] = field(default_factory=dict)  # raid id -> unix time the lockout ends
    lockout_dirty: set[str] = field(default_factory=set)
    saved_sig: tuple | None = None
    sel: int = 0  # selected target entity id (0 = none), server-kept (S-063)
    auto: bool = True  # auto-attack on the selected hostile target
    pause: str | None = None  # why the auto-attack is not swinging: range | los | facing | target
    combat_sent: tuple | None = None  # (sel, auto, pause) in the last snapshot
    deny_at: dict[str, int] = field(default_factory=dict)  # reason -> tick of the last `deny` event
    hp_frac: float = 0.0  # fractional hp the regeneration has not paid out yet
    queued: tuple[str, int] | None = None  # (act, tick of the press): the one ability key waiting for the windup to end
    slow_until: int = 0  # attacking: movement is slowed (no sprint, facing held) until this tick
    slow_mult: float = 1.0  # the movement factor of that window
    jump_n: int = 0  # ticks since the jump started; 0 = on the ground
    jump_ready: int = 0  # first tick a new jump may start
    jump_seen: int | None = None  # last `jump` press counter the client sent
    fall_immune_until: int = 0  # no fall damage before this tick (a damaging landing starts `balance.fall.immune_s`)
    stamina: float = 100.0
    stamina_max: float = 100.0
    stamina_spent: int = -10 ** 9  # tick of the last sprint or dodge spending; regen waits `stamina.regen_delay_s` after it
    exhausted: bool = False  # sprint emptied the pool: no sprint until `stamina.sprint_resume`
    stamina_sent: int | None = None  # rounded stamina in the last snapshot
    loot: dict[int, "Loot"] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    chat_times: deque = field(default_factory=deque)
    arena: Any = None  # PlayerArena while in an arena match
    arena_rating: dict[str, int] = field(default_factory=dict)  # mode -> Elo rating
    pvp_kills: int = 0
    pvp_recent: dict[int, float] = field(default_factory=dict)  # victim char id -> time of the last rewarded kill


@dataclass
class Loot(Entity):
    """Ground loot, stored on its owner only (D-19): never in the shared grid, never seen by anyone else."""
    rarity: str = "common"
    item: Any = None
    gold: int = 0
    expires: int = 0
