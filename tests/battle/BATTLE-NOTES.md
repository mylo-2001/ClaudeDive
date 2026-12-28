# Battle engine · 0.9.0

## Local play

Put app/scripts on the import path. The rules have no clock, I/O or persistence.
Call once per simulation tick, independent of rendering.

```python
import battle_rules as r
a = r.check({"name": "Niki", "parts": dict.fromkeys(r.PARTS, 0), "level": 1})
b = r.check(dict(a, name="Wave"))
s = r.new(42, a, b)
keys = r.RIGHT | r.JUMP
s, events = r.step(s, (keys, r.bot(s, 1, 2, 99)))
assert r.unpack(r.pack(s)) == s
```

- RATE is 30. Inputs are held masks, left 1, right 2, jump 4, dash 8,
  hit 16 and special 32. Release with 0. Bots use difficulty 1–3 and a
  separate fixed seed. No fighter data affects play. Keep both designs for
  drawing. check returns a detached copy or raises ValueError. Names are
  1–16 characters, letters or digits plus spaces, hyphen and underscore,
  with at least one letter. Parts in order are body, color, eyes, hat, weapon,
  aura and move, each 0–31. Level is 1–999.
- Arena 1000 × 500, ground y=0, up positive. Frozen State fields are seed,
  tick (total), players (host then guest), wins, drops (tuple of x,y pairs)
  and winner (-1 live, 0 or 1 final). A player has x, facing (±1), y, vy,
  dash, cooldown, recovery (ticks), charge, drops collected and score.
- Dashing blocks. Hits score 2, specials spend 3 charge and score 5 in range.
  Both can land in one tick. Every 900 ticks compare score, then drops, then
  a deterministic seeded coin toss. Starting sides alternate. First to two
  rounds wins at 1,800 or 2,700 ticks. Steps after win do nothing.
- Each event is (name, side, x, y, value). Hit gives attacker and impact
  point with score gained. Block identifies defender. Jump gives initial
  velocity. Dash and special give direction. Drop is spawn with side -1.
  Charge gives new charge. Round and win give side and total rounds won.
- Call reward("win" or "loss", first_today) once after a completed fight.
  Award 30 or 10 plus 15 for the daily first fight. No award on disconnect.
  level(points) gives (level, points into level, total needed for that level),
  100 per level and (999, 0, 0) at cap. The caller owns dates and storage.

## LAN integration

```python
from queue import SimpleQueue
from battle_net import Lobby
ui = SimpleQueue()
lobby = Lobby("Niki", a, lambda kind, data: ui.put((kind, data)))
lobby.start()  # only while the person has opened the lobby
# On UI exit call lobby.stop() even after trouble or over.
```

Callbacks run on the socket thread. Queue them promptly, never block or
manipulate the window there. people() returns a list of {id, name, level}.
Use the opaque hex id for invite(id), accept(id) or refuse(id). Both users
must compare all four digits directly and call confirm(True) only on an
exact match. Call confirm(False) for a mismatch. Never auto-confirm.

| Callback | Data |
| --- | --- |
| people | Current list |
| invited | Sender id |
| refused | Sender id on plain refusal, otherwise None |
| code | Four-character string, possibly leading zeros |
| ready | Match with side, seed and fighters ordered by side |
| state | (State, events) for that tick |
| paused, back | None |
| over | Winning side 0 or 1, or None for cancellation or timeout |
| trouble | Short error string |

Use match.send(mask) on changes, including 0 on release or focus loss.
match.stop() leaves this fight. lobby.stop() closes the socket and joins
the worker. No listener exists before start. The inviter runs the simulation.
The guest sends four tick-indexed inputs newest first, targeting about four
ticks ahead, bounded to twelve. Missing input is neutral. The referee sends
whole states. A missed frame can lose a sound or animation, but the next
snapshot restores the arena. After 0.5 s of silence the game pauses for up
to 3 s. A successful exchange resumes play. On timeout neither loses.
The referee repeats the final snapshot for 0.5 s. UDP cannot guarantee final
delivery through a partition.

## Binary protocol v1

All integers big endian, unsigned unless marked signed. Python struct formats
below omit the leading !. UDP port 49309, TTL 1. Discovery broadcasts once
per second on attached RFC1918 IPv4 subnets. Check the source against local
interface masks and the game port, then pin peers by address, id and token.
Each packet starts with four ASCII bytes `CDb1`, a one-byte kind
and a random 16-byte lobby id. H adds only a zero-padded UTF-8 name (64 bytes)
and level (u16). Other kinds add a 16-byte random invitation token.

| Kind | Remaining fields |
| --- | --- |
| I, R, A | Target id (16), empty refusal, or acceptance nonce (16) respectively |
| C | SHA-256 commitment (32) |
| P | Public value (256), fighter name and level as above, seven u8 parts |
| Y, X | Signed confirmation byte (0 waiting, 1 yes), or signed empty stop |
| D | Signed H4B, target tick then four masks |
| S | Signed snapshot, u8 count and ten event slots BbHHH with unused slots zero |
| Q, T | Signed pause challenge and response, eight bytes each |

Signed packets insert a u64 counter before the payload and append a full
HMAC-SHA256 over everything before the tag. Accept strictly increasing
counters per direction. Snapshot is IHBBbHH (seed, tick, wins, winner,
drop x,y with zero pair absent) then twice HbHbBBBBBH in Player field order,
39 bytes total. Event ids start at zero in order hit, block, jump, dash,
special, drop, charge, round, win. Direction -1 is encoded as 65535.
Reject packets of 512 bytes or larger, unknown kinds and invalid lengths.
Limit to 120 datagrams per source IP per one-second window, 128 source
buckets, 64 peers, four offers, one active exchange and 30 s to pair.

## Trust boundaries

Both sides generate fresh RFC 3526 group 14 exponents with secrets and
validate the public value range and subgroup. Context is magic, host id,
guest id, invitation token and acceptance nonce. Each commits to SHA-256
of context, side byte and P payload before revealing. HKDF-SHA256 uses the
hash of context and both ordered reveals as extract salt, the 256-byte DH
result as input, and magic plus host, guest, compare or seed for independent
expands. The compare output modulo 10000 gives the displayed digits.

**Game packets are authenticated, not encrypted.** Observers can read names,
designs, inputs and positions. Discovery and offers are unauthenticated.
A person in the middle can relay traffic or attempt two exchanges. The
commitments bind both reveals before comparison. An independent substitution
still has about one chance in 10,000 per try if people compare correctly.
Reject mismatches and avoid repeated attempts. No persistent identity,
cheat prevention against a modified referee, availability guarantee, or
constant-time guarantee for Python pow. Private interfaces can include VPNs
and virtual adapters. Reopen after changing networks. No UPnP, forwarding,
firewall changes, disk writes, chat, arbitrary commands or object loading.

## Validation on Windows, Python 3.14.3

From the repository root in PowerShell, the first command omits the long
match. The second runs everything.

```powershell
python -B -I -S -m unittest discover -s tests/battle -v
$env:BATTLE_FULL="1";python -B -I -S -m unittest discover -s tests/battle -v
```

All 18 passed in 73.193 seconds in the final full run. Two actual UDP
sockets used 127.0.0.1 with separate ephemeral ports. Tests substitute
loopback targets for broadcast and exercise subnet filtering with synthetic
interface records. The test transport delays each game packet by one
send interval, every seventh by three, drops every eleventh and duplicates
on every fifth send. This also produces out-of-order delivery.

| Measurement | Full match | Short sample |
| --- | ---: | ---: |
| Wall time | 60.60 s | 1.98 s |
| Delivered snapshots | 1,450 of 1,800 | 48 |
| Median host-to-guest delay | 31.4 ms | 31.7 ms |
| 95th percentile delay | 75.9 ms | 63.7 ms |
| Process CPU as a share of one core | 10.3% | 3.9% |

Both peers agreed on the winner. Every guest snapshot and event list
matched the corresponding referee tick. Delay measures callback times on
the same computer, excluding controller sampling and drawing. CPU includes
both peers and test polling. Values are observations, not performance limits.

Other tests cover the replay digest, immutable stepping, swapped designs
and levels, idle rounds, bot inputs, motion, charge, strict data checks,
refusal, dropped pairing messages, forged tags, changed reveals, independent
middle exchanges, invalid public values, a missing confirmation, pause,
resume and timeout. Loopback abuse cases include random bytes up to 65,000
bytes, 600 malformed profiles and eight simultaneous invitation attempts.

Still untested are physical Wi-Fi broadcast, real adapters and firewalls,
multiple machines, Linux and macOS execution, a live third-party relay,
independent security review and the separate window, art and command.

## Added after the first version
- Rules: a blow pushes and stuns, fighters do not overlap, one blow per press. `SIZE` in `battle_rules.py` is the size of a snapshot.
- Waits: `INTRO` and `BETWEEN` hold the referee while the window shows the pictures; snapshots of the same tick keep the line alive.
- `L`: the signature of the creator over the transcript of this key exchange. Without it the look 31 is shown as an ordinary one.
- `F` and `G`: who we are, for the score. Each ClaudeDive has a secret that never leaves the computer. `F` carries its public number, covered with a mask from the key exchange; `G` proves the secret with a key that only these two can work out. The score is kept under a hash of that key. Somebody who met both cannot play one of them.
- `L`, `F` and `G` go out only after both people compared the four digits.
- Challenges while the window is closed: none while a job runs, after a no two minutes of silence and ten for that address, after three in a row none until the person opens the game.
- `N`: after a match the line stays open for three minutes. Both sides send which match comes next and whether they want it; it begins only when both do, with a new seed from the same exchange. Silence of four seconds ends it.
- `test_game.py` plays two evenings of two people without the window. `BATTLE_FULL=1` turns the long match in real time on.
