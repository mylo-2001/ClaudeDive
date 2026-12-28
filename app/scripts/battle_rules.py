"""Deterministic two-player water duel. Call step 30 times per second.

Pass two bit masks, in host/guest order. Coordinates are in arena units,
x from the left and y above the floor. Events are (name, side, x, y, value) tuples (-1 for a falling drop). A hit scores points. Most
points after 30 seconds wins, then most drops, then a seeded coin toss.
A blow pushes the other away and stuns for a moment; bodies do not pass through each other, except in a dash.
Every blow needs a press of its own; a press a little early is remembered for five ticks.
The second round swaps starting sides. No cosmetic data enters the match.
"""
import struct
from typing import TypedDict

from dataclasses import dataclass, replace

RATE = 30
ROUND_TICKS = 30 * RATE
WIDTH, HEIGHT = 1000, 500
LEFT, RIGHT, JUMP, DASH, HIT, SPECIAL = (1 << i for i in range(6))
MASK = LEFT | RIGHT | JUMP | DASH | HIT | SPECIAL
PARTS = ("body", "color", "eyes", "hat", "weapon", "aura", "move")
MAX_CHARGE = 3
BODY = 62  # no closer than this, side by side
_U32 = 0xffffffff


class Fighter(TypedDict):
    name: str
    parts: dict[str, int]
    level: int


Event = tuple[str, int, int, int, int]


def check(fighter) -> Fighter:
    """Only plain records, short display labels and numeric catalog indices."""
    if type(fighter) is not dict or fighter.keys() != {"name", "parts", "level"}:
        raise ValueError("invalid fighter")
    name, parts, rank = fighter["name"], fighter["parts"], fighter["level"]
    if not (type(name) is str and 1 <= len(name) <= 16 and name == name.strip()
            and any(c.isalpha() for c in name)
            and all(c.isalnum() or c in " _-" for c in name)
            and type(parts) is dict and parts.keys() == set(PARTS)
            and all(type(n) is int and 0 <= n <= 31 for n in parts.values())
            and type(rank) is int and 1 <= rank <= 999):
        raise ValueError("invalid fighter fields")
    return Fighter(name=name, parts={k: parts[k] for k in PARTS}, level=rank)


def reward(result, first_today):
    """Award once per completed match. The caller tracks the local date."""
    if result not in ("win", "loss") or type(first_today) is not bool:
        raise ValueError("expected win/loss and a daily flag")
    return (30 if result == "win" else 10) + (15 if first_today else 0)


def level(xp):
    if type(xp) is not int or xp < 0:
        raise ValueError("expected nonnegative points")
    return (999, 0, 0) if xp >= 99800 else (1 + xp // 100, xp % 100, 100)


@dataclass(frozen=True)
class Player:
    x: int
    facing: int
    y: int = 0
    vy: int = 0
    dash: int = 0
    cooldown: int = 0
    recovery: int = 0
    charge: int = 0
    drops: int = 0
    score: int = 0
    stun: int = 0
    push: int = 0
    held: int = 0
    want: int = 0


def _start(index):
    pair = Player(180, 1), Player(WIDTH - 180, -1)
    return pair[::-1] if index % 2 else pair


@dataclass(frozen=True)
class State:
    seed: int
    tick: int = 0
    players: tuple = _start(0)
    wins: tuple = (0, 0)
    drops: tuple = ()
    winner: int = -1


def new(seed: int, a: Fighter, b: Fighter) -> State:
    check(a)
    check(b)
    if type(seed) is not int or not 0 <= seed <= _U32:
        raise ValueError("expected an unsigned 32-bit seed")
    return State(seed)


def _random(seed, index):
    # Counter-based mixing keeps bot decisions independent of drop generation.
    x = (seed + 0x9e3779b9 * (index + 1)) & _U32
    x = ((x ^ (x >> 16)) * 0x85ebca6b) & _U32
    x = ((x ^ (x >> 13)) * 0xc2b2ae35) & _U32
    return x ^ (x >> 16)


def _move(p, other, keys, i, events):
    held = int(bool(keys & HIT))
    want = 5 if held and not p.held else max(0, p.want - 1)
    push, stun = p.push, p.stun
    if stun:
        keys = want = 0
    dx = int(bool(keys & RIGHT)) - int(bool(keys & LEFT))
    face = (1 if other.x > p.x else -1) if p.x != other.x else p.facing
    y, vy = p.y, p.vy
    dash, cd, recovery = p.dash, max(0, p.cooldown - 1), max(0, p.recovery - 1)
    if dash:
        face = p.facing
    elif keys & DASH and not cd and not recovery:
        dash, cd, face = 5, 36, dx or face
        events.append(("dash", i, p.x, y, face))
    if keys & JUMP and not (y or dash):
        vy = 20
        events.append(("jump", i, p.x, y, vy))
    y = max(0, y + vy)
    distance = push if stun else 22 * face if dash else dx * 7
    moved = replace(p, x=max(0, min(WIDTH, p.x + distance)), facing=face,
                    y=y, vy=vy - 2 if y else 0, dash=max(0, dash - 1),
                    cooldown=cd, recovery=recovery, stun=max(0, stun - 1),
                    push=push - 2 * ((push > 0) - (push < 0)), held=held, want=want)
    return moved, bool(dash)


def _apart(players, moved):
    """Two bodies side by side keep their room; at the wall the other one gives way."""
    a, b = players
    gap = BODY - abs(a.x - b.x)
    if gap <= 0 or abs(a.y - b.y) >= 64 or moved[0][1] or moved[1][1]:
        return
    side = 1 if (a.x, -a.facing) < (b.x, -b.facing) else -1  # on one spot: who looks to the right stands left
    half = (gap + 1) // 2
    ax, bx = a.x - side * half, b.x + side * half
    low, high = min(ax, bx), max(ax, bx)
    shift = -min(0, low) - max(0, high - WIDTH)
    players[0], players[1] = replace(a, x=ax + shift), replace(b, x=bx + shift)


def _water(state, players, events):
    falling = list(state.drops)
    if state.tick % 60 == 15:
        x = 40 + _random(state.seed, state.tick) % (WIDTH - 79)
        falling.append((x, 300))
        events.append(("drop", -1, x, 300, 0))
    remaining = []
    for x, y in falling:
        y -= 6
        distances = [abs(p.x - x) if p.y <= y <= p.y + 64 else WIDTH + 1
                     for p in players]
        best = min(distances)
        if best <= 32:
            # Equidistant fighters share a drop, regardless of iteration order.
            for i, d in enumerate(distances):
                if d == best:
                    p = players[i]
                    players[i] = replace(p, charge=min(MAX_CHARGE, p.charge + 1),
                                         drops=p.drops + 1)
                    events.append(("charge", i, x, y, players[i].charge))
        elif y > 0:
            remaining.append((x, y))
    return tuple(remaining)


def step(state: State, inputs) -> tuple[State, list[Event]]:
    a, b = inputs
    if any(type(k) is not int or not 0 <= k <= MASK for k in (a, b)):
        raise ValueError("invalid input")
    if state.winner != -1:
        return state, []
    events = []
    moved = [_move(state.players[i], state.players[1-i], k, i, events)
             for i, k in enumerate((a, b))]
    players = [p for p, _ in moved]
    _apart(players, moved)
    drops = _water(state, players, events)
    # Both attacks resolve against the same positions, even on a trade.
    blows = []
    for i, k in enumerate((a, b)):
        p, target = players[i], players[1-i]
        if moved[i][1] or p.recovery or state.players[i].stun:
            continue
        special = bool(k & SPECIAL and p.charge == MAX_CHARGE)
        if not (special or p.want):
            continue
        if special:
            events.append(("special", i, p.x, p.y, p.facing))
        score = 0
        if (abs(p.x - target.x) <= (310 if special else 95)
                and abs(p.y - target.y) <= (120 if special else 58)):
            if moved[1-i][1]:
                events.append(("block", 1-i, target.x, target.y, 0))
            else:
                score = 5 if special else 2
                events.append(("hit", i, target.x, target.y, score))
                blows.append((1-i, p.facing, special))
        players[i] = replace(p, score=p.score + score, recovery=21 if special else 12,
                             charge=0 if special else p.charge, want=0)
    for i, way, special in blows:
        players[i] = replace(players[i], stun=14 if special else 9, push=way * (24 if special else 16), want=0)

    tick = state.tick + 1
    wins = list(state.wins)
    winner = -1
    if tick % ROUND_TICKS == 0:
        ranks = [(p.score, p.drops) for p in players]
        side = (_random(state.seed, tick) & 1 if ranks[0] == ranks[1]
                else int(ranks[1] > ranks[0]))
        wins[side] += 1
        p = players[side]
        events.append(("round", side, p.x, p.y, wins[side]))
        if wins[side] == 2:
            winner = side
            events.append(("win", side, p.x, p.y, 2))
        else:
            players, drops = _start(sum(wins)), ()
    return State(state.seed, tick, tuple(players), tuple(wins), drops, winner), events


def bot(state, side, level, seed):
    if (type(side) is not int or side not in (0, 1) or type(level) is not int
            or level not in (1, 2, 3) or type(seed) is not int):
        raise ValueError("invalid bot settings")
    if state.winner != -1:
        return 0
    p, enemy = state.players[side], state.players[1-side]
    roll = _random(seed, state.tick // (12, 7, 4)[level-1])
    if roll % 100 < (45, 18, 2)[level-1]:
        return 0
    distance = abs(p.x - enemy.x)
    goal = enemy.x
    if level >= 2 and state.drops and p.charge < MAX_CHARGE:
        x, y = state.drops[0]
        if abs(x - p.x) <= y * 7 // 6 + 30:
            goal = x
    keys = (RIGHT if goal > p.x else LEFT) if abs(goal - p.x) > 10 else 0
    if distance <= 310 and p.charge == MAX_CHARGE:
        return keys | SPECIAL
    if distance <= 95:
        if level == 3 and not enemy.recovery and not p.cooldown and not p.recovery:
            return keys | DASH
        return keys if p.held else keys | HIT
    if level >= 2 and enemy.y > 55 and distance < 170:
        return keys | JUMP
    return keys | (DASH if level == 3 and abs(goal - p.x) > 150 else 0)


# One drop at a time (50 ticks of flight, 60 between spawns).
_HEADER = struct.Struct("!IHBBbHH")
_PLAYER = struct.Struct("!HbHbBBBBBHBbBB")
SIZE = _HEADER.size + 2 * _PLAYER.size


def pack(state: State) -> bytes:
    if not isinstance(state, State) or len(state.players) != 2 or len(state.drops) > 1:
        raise ValueError("invalid state")
    try:
        data = _encode(state)
    except (AttributeError, struct.error, TypeError) as exc:
        raise ValueError("invalid state") from exc
    if unpack(data) != state:
        raise ValueError("noncanonical state")
    return data


def _encode(state):
    x, y = state.drops[0] if state.drops else (0, 0)
    return _HEADER.pack(state.seed, state.tick, *state.wins, state.winner, x, y) + b"".join(
        _PLAYER.pack(p.x, p.facing, p.y, p.vy, p.dash, p.cooldown, p.recovery,
                     p.charge, p.drops, p.score, p.stun, p.push, p.held, p.want) for p in state.players)


def unpack(data: bytes) -> State:
    if type(data) is not bytes or len(data) != SIZE:
        raise ValueError("bad snapshot size")
    seed, tick, a, b, winner, x, y = _HEADER.unpack_from(data)
    if (tick > 3 * ROUND_TICKS or a + b != tick // ROUND_TICKS or max(a, b) > 2
            or winner != (0 if a == 2 else 1 if b == 2 else -1)
            or (winner != -1 and tick % ROUND_TICKS)):
        raise ValueError("bad round")
    drops = ()
    if (x, y) != (0, 0):
        age = (tick - 16) % 60
        if (tick < 16 or y != 294 - 6 * age or y <= 0
                or x != 40 + _random(seed, tick - age - 1) % (WIDTH - 79)):
            raise ValueError("bad drop")
        drops = ((x, y),)
    players = []
    for i in range(2):
        p = Player(*_PLAYER.unpack_from(data, _HEADER.size + i * _PLAYER.size))
        flight = (20 - p.vy) // 2
        if (p.y != (flight * (21 - flight) if p.y else 0) or not p.y and p.vy
                or p.dash and p.cooldown != p.dash + 32
                or p.x > WIDTH or p.facing not in (-1, 1) or p.y > 110 or p.vy % 2
                or not -20 <= p.vy <= 18 or p.dash > 4 or p.cooldown > 36
                or p.recovery > 21 or p.charge > MAX_CHARGE or p.drops > 15
                or p.charge > p.drops or p.score > 175
                or p.stun > 14 or abs(p.push) > 24 or p.push % 2 or p.push and not p.stun
                or p.held > 1 or p.want > 5):
            raise ValueError("bad player")
        players.append(p)
    if winner == -1 and tick % ROUND_TICKS == 0 and (tuple(players) != _start(a+b) or drops):
        raise ValueError("bad round start")
    return State(seed, tick, tuple(players), (a, b), drops, winner)
