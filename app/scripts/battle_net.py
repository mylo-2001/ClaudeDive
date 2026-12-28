"""Direct LAN battle. Authenticated game data is visible to the LAN.

One worker owns the socket and simulation. Callbacks run there and should
enqueue UI work without blocking. See tests/battle/BATTLE-NOTES.md.
"""
import ctypes as c
import hashlib
import hmac
import ipaddress as ip
import queue
import secrets
import select
import socket
import struct
import sys
import threading
import time

if __package__:
    from . import battle_rules as rules
else:
    import battle_rules as rules
if __package__:
    from . import battle_crown as crown
else:
    import battle_crown as crown


PORT = 49309
INTRO, BETWEEN = 4.8, 4.6  # seconds in which the window shows who fights, and who won the round
_MAGIC = b"CDb1"
_HEADER = struct.Struct("!4sc16s")
_PROFILE = struct.Struct("!64sH")
_PARTS = struct.Struct("!7B")
_AGAIN = struct.Struct("!IB")  # which match of the evening, and whether this side wants it
_INPUT = struct.Struct("!H4B")
_EVENT = struct.Struct("!BbHHH")
_NAMES = ("hit", "block", "jump", "dash", "special", "drop", "charge", "round", "win")
_EVENTS = 10
_STATE_SIZE = rules.SIZE + 1 + _EVENT.size * _EVENTS
_PRIVATE = tuple(map(ip.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))

# RFC 3526, group 14. Generator 2, prime-order subgroup.
_P = int("""
FFFFFFFF FFFFFFFF C90FDAA2 2168C234 C4C6628B 80DC1CD1
29024E08 8A67CC74 020BBEA6 3B139B22 514A0879 8E3404DD
EF9519B3 CD3A431B 302B0A6D F25F1437 4FE1356D 6D51C245
E485B576 625E7EC6 F44C42E9 A637ED6B 0BFF5CB6 F406B7ED
EE386BFB 5A899FA5 AE9F2411 7C4B1FE6 49286651 ECE45B3D
C2007CB8 A163BF05 98DA4836 1C55D39A 69163FA8 FD24CF5F
83655D23 DCA3AD96 1C62F356 208552BB 9ED52907 7096966D
670C354E 4ABC9804 F1746C08 CA18217C 32905E46 2E36CE3B
E39E772C 180E8603 9B2783A2 EC07A28F B5C55DF0 6F4C52C9
DE2BCBF6 95581718 3995497C EA956AE5 15D22618 98FA0510
15728E5A 8AACAA68 FFFFFFFF FFFFFFFF
""".replace(" ", "").replace("\n", ""), 16)


def _interfaces():
    """IPv4 address and netmask bytes. Never resolve hostnames or probe routes."""
    if sys.platform == "win32":
        table = c.WinDLL("iphlpapi").GetIpAddrTable
        table.argtypes = [c.c_void_p, c.POINTER(c.c_ulong), c.c_int]
        table.restype = c.c_ulong
        size = c.c_ulong()
        if table(None, c.byref(size), 0) != 122:
            return
        buf = c.create_string_buffer(size.value)
        if table(buf, c.byref(size), 0):
            return
        for i in range(struct.unpack_from("=I", buf)[0]):
            pos = 4 + 24 * i  # MIB_IPADDRROW
            yield buf[pos:pos+4], buf[pos+8:pos+12]
        return

    class Interface(c.Structure):
        pass
    ptr = c.POINTER(Interface)
    Interface._fields_ = [("next", ptr), ("name", c.c_char_p), ("flags", c.c_uint),
                          ("address", c.c_void_p), ("mask", c.c_void_p)]
    libc = c.CDLL(None)
    libc.getifaddrs.argtypes = [c.POINTER(ptr)]
    libc.freeifaddrs.argtypes = [ptr]
    libc.freeifaddrs.restype = None
    head = ptr()
    if libc.getifaddrs(c.byref(head)):
        return
    try:
        current = head
        while current:
            item = current.contents
            current = item.next
            if not (item.flags & 1 and item.flags & 2 and item.address and item.mask):
                continue
            family = (c.c_ubyte.from_address(item.address + 1).value if sys.platform == "darwin"
                      else c.c_ushort.from_address(item.address).value)
            if family == socket.AF_INET:
                yield c.string_at(item.address + 4, 4), c.string_at(item.mask + 4, 4)
    finally:
        libc.freeifaddrs(head)


def _networks():
    result = set()
    for addr, mask in _interfaces():
        try:
            net = ip.IPv4Network((ip.IPv4Address(addr), socket.inet_ntoa(mask)), strict=False)
        except ValueError:
            continue
        if net.prefixlen < 31 and any(net.subnet_of(r) for r in _PRIVATE):
            result.add(net)
    return tuple(result)


def _profile(name, level):
    rules.check(dict(name=name, level=level, parts=dict.fromkeys(rules.PARTS, 0)))
    return _PROFILE.pack(name.encode(), level)


def _read_profile(data):
    raw, level = _PROFILE.unpack(data)
    name = raw.rstrip(b"\0").decode()
    if _profile(name, level) != data:
        raise ValueError("profile")
    return name, level


def _design(f):
    return _profile(f["name"], f["level"]) + _PARTS.pack(*(f["parts"][k] for k in rules.PARTS))


def _read_design(data):
    name, level = _read_profile(data[:_PROFILE.size])
    parts = dict(zip(rules.PARTS, _PARTS.unpack(data[_PROFILE.size:])))
    return rules.check(dict(name=name, level=level, parts=parts))


def _plain(f):
    """The look of the creator without the proof becomes an ordinary one."""
    return dict(f, parts={k: 0 if v == 31 else v for k, v in f["parts"].items()})


def _hash(data):
    return hashlib.sha256(data).digest()


def _mac(key, data):
    return hmac.digest(key, data, "sha256")


def _commit(context, side, reveal):
    return _hash(context + bytes([side]) + reveal)


def _stream(key, label):
    return b"".join(_mac(key, _MAGIC + label + bytes([i])) for i in range(8))


def _public(secret):
    return pow(2, int.from_bytes(secret, "big") + 2, _P)


def _shared(secret, public):
    """What only these two ClaudeDives can work out. The same every time they meet."""
    if not 2 <= public <= _P - 2 or pow(public, (_P - 1) // 2, _P) != 1:
        raise ValueError("invalid identity")
    return _hash(b"ClaudeDive battle friends\0" + pow(public, int.from_bytes(secret, "big") + 2, _P).to_bytes(256, "big"))


def _derive(context, side, exponent, own, remote):
    peer = int.from_bytes(remote[:256], "big")
    if not 2 <= peer <= _P - 2 or pow(peer, (_P - 1) // 2, _P) != 1:
        raise ValueError("invalid public value")
    shared = pow(peer, exponent, _P).to_bytes(256, "big")
    transcript = _hash(context + (remote + own if side else own + remote))
    prk = _mac(transcript, shared)  # HKDF-Extract, then single-block expands
    def expand(label):
        return _mac(prk, _MAGIC + label + b"\x01")
    keys = (expand(b"host"), expand(b"guest"))
    code = int.from_bytes(expand(b"compare"), "big") % 10000
    masks = (_stream(prk, b"who host"), _stream(prk, b"who guest"))
    return keys[side], keys[1-side], f"{code:04d}", expand(b"seed"), masks[side], masks[1-side], transcript


def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b, strict=True))


def _snapshot(state, events):
    body = b"".join(_EVENT.pack(_NAMES.index(k), i, x, y, v & 65535)
                    for k, i, x, y, v in events)
    return rules.pack(state) + bytes([len(events)]) + body.ljust(_EVENT.size * _EVENTS, b"\0")


def _read_snapshot(data):
    if len(data) != _STATE_SIZE:
        raise ValueError("snapshot size")
    state = rules.unpack(data[:rules.SIZE])
    n, body = data[rules.SIZE], data[rules.SIZE+1:]
    if n > _EVENTS or any(body[n * _EVENT.size:]):
        raise ValueError("events")
    events = []
    for k, i, x, y, v in _EVENT.iter_unpack(body[:n * _EVENT.size]):
        values = ((2, 5), (0,), (20,), (1, 65535), (1, 65535), (0,), (1, 2, 3), (1, 2), (2,))
        if (k >= len(_NAMES) or i not in ((-1,) if k == 5 else (0, 1))
                or x > rules.WIDTH or y > rules.HEIGHT or v not in values[k]):
            raise ValueError("event")
        events.append((_NAMES[k], i, x, y, -1 if v == 65535 else v))
    return state, events


class Match:
    def __init__(self, lobby, side, seed, fighters, friend):
        self._lobby, self.friend = lobby, friend  # the same number each time the same ClaudeDive comes
        self.side, self.seed, self.fighters = side, seed, fighters
        self._input = 0

    def send(self, input):
        if type(input) is not int or not 0 <= input <= rules.MASK:
            raise ValueError("invalid input")
        self._input = input

    def stop(self):
        self._lobby._request("stop", self)


class _Session:
    def __init__(self, lobby, peer, addr, token, side, now):
        self.peer, self.addr, self.token, self.side = peer, addr, token, side
        self.ids = (peer + lobby._id) if side else (lobby._id + peer)
        self.deadline, self.retry = now + 30, 0
        self.nonce = self.context = self.commit = self.reveal = None
        self.tx = self.rx = self.code = self.match = None
        self.confirmed = self.other = False
        self.seal, self.crown = b"", False
        self.friend, self.pair, self.game, self.rest = None, None, 0, None
        self.sent = self.received = 0
        self.last = self.next = now
        self.paused = self.finished = None
        self.history = {}
        self.latest = 0
        self.events = []

    def prepare(self, nonce, fighter):
        self.nonce = nonce
        self.context = _MAGIC + self.ids + self.token + nonce
        self.exponent = secrets.randbits(320) + 2
        self.reveal = pow(2, self.exponent, _P).to_bytes(256, "big") + _design(fighter)


class Lobby:
    _bind = ("", PORT)

    def __init__(self, name, fighter, on, sign=None, take=None, who=None):
        self._who = who or secrets.token_bytes(32)  # secret: it never leaves this computer, only a proof of it does
        self._sign, self._take = sign, take
        self._fighter = rules.check(fighter)
        self._profile = _profile(name, self._fighter["level"])
        self._on = on
        self._lock = threading.Lock()
        self._thread = self._sock = None
        self._halt = threading.Event()
        self._halt.set()
        self._commands = queue.Queue(32)
        self._public = ()
        self._session = None

    def _routes(self):
        self._nets = _networks()
        if not self._nets:
            raise OSError("no private IPv4 subnet")
        return [(str(n.broadcast_address), PORT) for n in self._nets]

    def _allowed(self, addr):
        host = ip.IPv4Address(addr[0])
        return addr[1] == PORT and any(n.network_address < host < n.broadcast_address
                                       for n in self._nets)

    def start(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._id = bytes.fromhex(self._take["id"]) if self._take else secrets.token_bytes(16)
            self._commands = queue.Queue(32)
            self._session = None
            self._peers, self._offers, self._rates = {}, {}, {}
            self._public = ()
            if self._take:  # an invitation that came while the window was closed goes on here
                t, now = self._take, time.monotonic()
                peer, addr = bytes.fromhex(t["peer"]), (str(ip.IPv4Address(t["addr"])), PORT)
                self._peers[peer] = addr, t["name"], t["level"], now
                self._offers[peer] = bytes.fromhex(t["token"]), now + 25
                self._take = None
            self._halt.clear()
            self._thread = threading.Thread(target=self._loop, name="battle", daemon=True)
            self._thread.start()

    def stop(self):
        with self._lock:
            self._halt.set()
            thread = self._thread
            if self._sock:
                self._sock.close()
        if thread and thread is not threading.current_thread():
            thread.join()

    def people(self):
        return [dict(person) for person in self._public]

    def where(self, id):
        """The address of somebody in the list."""
        return next((addr[0] for p, (addr, *_) in list(self._peers.items()) if p.hex() == id), "")

    def hand(self, id):
        """Stops, and gives what another Lobby needs to answer this invitation. None when it is gone."""
        mine, peers, offers = self._id, self._peers, self._offers
        self.stop()
        peer = next((p for p in offers if p.hex() == id and p in peers), None)
        if not peer:
            return None
        addr, name, level, _ = peers[peer]
        return dict(id=mine.hex(), peer=id, addr=addr[0], name=name, level=level, token=offers[peer][0].hex())

    def _request(self, op, arg):
        if not self._halt.is_set():
            self._commands.put_nowait((op, arg))

    def invite(self, id):
        self._request("invite", id)

    def accept(self, id):
        self._request("accept", id)

    def refuse(self, id):
        self._request("refuse", id)

    def confirm(self, yes):
        if type(yes) is not bool:
            raise ValueError("expected boolean")
        s = self._session
        if s and s.code is not None and not s.match:
            self._request("yes" if yes else "no", s)

    def _emit(self, kind, data=None):
        if not self._halt.is_set():
            self._on(kind, data)

    def _publish(self):
        self._public = tuple(dict(id=p.hex(), name=name, level=level)
                             for p, (addr, name, level, seen) in self._peers.items())
        self._emit("people", self.people())

    def _send(self, addr, packet):
        try:
            self._sock.sendto(packet, addr)
        except OSError:
            pass  # UDP loss, including transient interface errors

    def _plain(self, addr, kind, body):
        self._send(addr, _HEADER.pack(_MAGIC, kind, self._id) + body)

    def _signed(self, s, kind, body):
        s.sent += 1
        data = _HEADER.pack(_MAGIC, kind, self._id) + s.token + struct.pack("!Q", s.sent) + body
        self._send(s.addr, data + _mac(s.tx, data))

    def _over(self, s, winner, now):
        """The match is over; the line stays open for a while, so that both can want another one without a new number."""
        s.match = s.finished = s.paused = None
        s.confirmed = s.other = s.awaiting_play = False
        s.history, s.events, s.latest = {}, [], 0
        s.rest, s.last, s.retry = now, now, 0
        self._emit("over", winner)

    def _resting(self, s, now):
        if now - s.last > 4 or now - s.rest > 180:
            self._end("left")
        elif now >= s.retry:
            s.retry = now + .3
            self._signed(s, b"N", _AGAIN.pack(s.game + 1, s.confirmed))

    def _greet(self, s):
        """All the friend needs to begin; repeated until it has begun there too."""
        if s.game:
            return self._signed(s, b"N", _AGAIN.pack(s.game, 1))
        if s.confirmed and s.other:  # who we are goes out only after both people compared the number
            self._signed(s, b"F", _xor(_public(self._who).to_bytes(256, "big"), s.mask))
            if s.seal:
                self._signed(s, b"L", s.seal)
            if s.pair:  # and whether the signature of the creator belongs to it, so that nobody begins before it came
                self._signed(s, b"G", _mac(s.pair, s.transcript + bytes([s.side])) + bytes([bool(s.seal)]))
        self._signed(s, b"Y", bytes([s.confirmed]))

    def _end(self, kind, data=None):
        self._session = None
        self._emit(kind, data)

    def _command(self, op, arg, now):
        s = self._session
        if op in ("yes", "no", "stop"):
            if not s:
                return
            if op == "stop" and s.match is arg or op == "no" and s is arg and not s.match:
                self._signed(s, b"X", b"")
                self._end("over" if s.match else "left" if s.rest else "refused")
            elif op == "yes" and s is arg and not s.match:
                s.confirmed = True
                s.retry = 0
            return
        if not isinstance(arg, str) or len(arg) != 32:
            return
        peer = next((p for p in self._peers if p.hex() == arg), None)
        if not peer:
            return
        addr = self._peers[peer][0]
        if op == "invite" and not s and len(self._offers) < 4:
            self._session = _Session(self, peer, addr, secrets.token_bytes(16), 0, now)
        elif peer in self._offers:
            token, expiry = self._offers.pop(peer)
            if expiry <= now:
                return
            if op == "refuse":
                self._plain(addr, b"R", token)
            elif op == "accept" and not s:
                s = _Session(self, peer, addr, token, 1, now)
                s.prepare(secrets.token_bytes(16), self._fighter)
                self._session = s

    def _receive(self, data, addr, now):
        if not self._allowed(addr):
            return
        host = addr[0]
        if host not in self._rates and len(self._rates) >= 128:
            return
        start, count = self._rates.get(host, (now, 0))
        if now - start >= 1:
            start, count = now, 0
        if count >= 120:
            return
        self._rates[host] = start, count + 1
        if not _HEADER.size <= len(data) < 512:
            return
        magic, kind, peer = _HEADER.unpack_from(data)
        if magic != _MAGIC or peer == self._id:
            return
        body = data[_HEADER.size:]
        if kind == b"H":
            name, level = _read_profile(body)
            old = self._peers.get(peer)
            if old and old[0] != addr or not old and len(self._peers) >= 64:
                return
            self._peers[peer] = addr, name, level, now
            if not old or old[1:3] != (name, level):
                self._publish()
            return
        token, payload = body[:16], body[16:]
        s = self._session
        if kind == b"I" and not s and payload == self._id:
            if (peer in self._peers and self._peers[peer][0] == addr
                    and peer not in self._offers and len(self._offers) < 4):
                self._offers[peer] = token, now + 30
                self._emit("invited", peer.hex())
            return
        if not s or (peer, addr, token) != (s.peer, s.addr, s.token):
            return
        if kind == b"R" and not payload and not s.nonce:
            self._end("refused", peer.hex())
        elif kind == b"A" and not s.side and not s.nonce and len(payload) == 16:
            s.prepare(payload, self._fighter)
            s.retry = 0
        elif kind == b"C" and s.context and not s.commit and len(payload) == 32:
            s.commit = payload
            s.retry = 0
        elif kind == b"P" and s.commit and not s.tx and len(payload) == 329:
            if not hmac.compare_digest(s.commit, _commit(s.context, 1-s.side, payload)):
                self._end("trouble", "commitment mismatch")
                return
            try:
                remote = _read_design(payload[256:])
                s.tx, s.rx, s.code, s.base, s.mask, s.unmask, s.transcript = _derive(s.context, s.side, s.exponent, s.reveal, payload)
            except ValueError:
                self._end("trouble", "invalid opponent")
                return
            s.exponent = None
            s.seed = int.from_bytes(s.base[:4], "big")
            if self._sign:
                s.seal = self._sign(s.transcript + bytes([s.side]))
            s.fighters = (remote, self._fighter) if s.side else (self._fighter, remote)
            s.retry = 0
            self._emit("code", s.code)
        elif s.rx and kind in (b"Y", b"X", b"D", b"S", b"Q", b"T", b"L", b"F", b"G", b"N"):
            lengths = {b"Y": 1, b"X": 0, b"D": _INPUT.size, b"S": _STATE_SIZE, b"Q": 8, b"T": 8, b"L": crown.SIZE, b"F": 256, b"G": 33, b"N": _AGAIN.size}
            if len(payload) != 40 + lengths[kind]:
                return
            counter = int.from_bytes(payload[:8], "big")
            if counter <= s.received or not hmac.compare_digest(payload[-32:], _mac(s.rx, data[:-32])):
                return
            self._authenticated(s, kind, payload[8:-32], counter, now)

    def _authenticated(self, s, kind, body, counter, now):
        if s.finished is not None:
            return
        if kind == b"Q" and s.side and s.match:
            s.received = counter
            self._signed(s, b"T", body)
            return
        if kind == b"X":
            self._end("over" if s.match else "left" if s.rest else "refused")
            return
        if kind == b"N":
            game, want = _AGAIN.unpack(body)
            if s.rest is None or game != s.game + 1 or want > 1:
                return
            if want and not s.other:
                s.other = True
                self._emit("wants")
        elif kind == b"F":
            if s.match or s.rest is not None or s.pair or not s.confirmed:
                return
            s.pair = _shared(self._who, int.from_bytes(_xor(body, s.unmask), "big"))
            s.retry = 0
        elif kind == b"G":
            if s.match or s.rest is not None or s.friend or not s.pair or body[32] > s.crown or not hmac.compare_digest(body[:32], _mac(s.pair, s.transcript + bytes([1-s.side]))):
                return
            s.friend = _hash(s.pair + b"score")[:16]
        elif kind == b"Y":
            if body not in (b"\x00", b"\x01") or s.match or s.rest is not None:
                return
            s.other |= bool(body[0])
        elif kind == b"L":
            if s.match or s.rest is not None or not s.crown and not crown.good(body, s.transcript + bytes([1-s.side])):
                return
            s.crown = True
        elif not s.match:
            return
        elif kind == b"T" and not s.side and s.paused is not None and body == s.probe:
            pass
        elif kind == b"D" and not s.side:
            tick, *keys = _INPUT.unpack(body)
            current = s.state.tick
            if max(keys) > rules.MASK or not current - 60 < tick <= current + 12:
                return
            if tick <= max(current, s.latest):  # nothing new to play, but the friend is there
                s.received, s.last, s.awaiting_play = counter, now, False
                if s.paused is not None:
                    s.paused = None
                    self._emit("back")
                return
            s.latest = tick
            for index, key in enumerate(keys):
                if tick - index > current:
                    s.history.setdefault(tick - index, key)
        elif kind == b"S" and s.side:
            state, events = _read_snapshot(body)
            if state.seed != s.seed or state.tick < s.state.tick:
                return
            if state.tick == s.state.tick:  # the referee waits between the rounds: alive, nothing new
                s.received, s.last, s.awaiting_play = counter, now, False
                if s.paused is not None:
                    s.paused = None
                    self._emit("back")
                return
        else:
            return
        s.received, s.last = counter, now
        if s.paused is not None:
            s.paused = None
            self._emit("back")
        if s.other and s.confirmed and s.friend and not s.match:
            if s.rest is not None:
                s.game, s.rest = s.game + 1, None
                s.seed = int.from_bytes(_mac(s.base, struct.pack("!I", s.game))[:4], "big")
            self._greet(s)
            s.state = rules.new(s.seed, *s.fighters)
            shown = [f if (s.crown if i != s.side else self._sign) else _plain(f) for i, f in enumerate(s.fighters)]
            s.match = Match(self, s.side, s.seed, tuple(map(rules.check, shown)), s.friend.hex())
            s.next = s.retry = now
            s.hold = now + INTRO
            s.awaiting_play = True
            self._emit("ready", s.match)
        if kind in (b"D", b"S"):
            s.awaiting_play = False
        if kind == b"S":
            s.state = state
            self._emit("state", (state, events))
            if state.winner != -1:
                self._over(s, state.winner, now)

    def _handshake(self, s, now):
        if now >= s.deadline:
            self._end("trouble", "invitation expired")
            return
        if now < s.retry:
            return
        s.retry = now + .2
        if not s.nonce:
            self._plain(s.addr, b"I", s.token + s.peer)
            return
        if not s.received:
            if s.side and not s.commit:
                self._plain(s.addr, b"A", s.token + s.nonce)
            self._plain(s.addr, b"C", s.token + _commit(s.context, s.side, s.reveal))
            if s.commit:
                self._plain(s.addr, b"P", s.token + s.reveal)
        if s.tx:
            self._greet(s)

    def _play(self, s, now):
        if s.finished is not None:
            if now >= s.finished:
                self._over(s, s.state.winner, now)
            elif now >= s.next:
                self._signed(s, b"S", _snapshot(s.state, s.events))
                s.next = now + .06
            return
        if s.awaiting_play and now >= s.retry:
            self._greet(s)
            s.retry = now + .15
        if now - s.last > .5:
            if s.paused is None:
                s.paused = now
                s.probe = secrets.token_bytes(8)
                self._emit("paused")
            elif now - s.paused >= 3:
                self._end("over")
                return
        if now < s.next:
            return
        s.next = max(s.next + 1 / rules.RATE, now + .001)
        if s.side:
            # Number guest inputs a few frames ahead of the latest snapshot.
            # Never run further ahead than that, or a pause would leave a lasting delay.
            tick = s.latest if s.latest > s.state.tick + 5 else max(s.latest + 1, s.state.tick + 4)
            s.latest = tick
            s.history[tick] = s.match._input
            keys = [s.history.get(tick-i, 0) for i in range(4)]
            s.history = {t: k for t, k in s.history.items() if t > tick - 4}
            self._signed(s, b"D", _INPUT.pack(tick, *keys))
        elif s.paused is not None:
            self._signed(s, b"Q", s.probe)
        elif now < s.hold:
            if now >= s.retry:
                s.retry = now + .1
                self._signed(s, b"S", _snapshot(s.state, []))
        else:
            remote = s.history.pop(s.state.tick + 1, 0)
            s.state, s.events = rules.step(s.state, (s.match._input, remote))
            self._signed(s, b"S", _snapshot(s.state, s.events))
            self._emit("state", (s.state, s.events))
            if s.state.tick % rules.ROUND_TICKS == 0:
                s.hold = now + BETWEEN
            if s.state.winner != -1:
                s.finished = now + .5

    def _loop(self):
        try:
            targets = self._routes()
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, 1)
                sock.bind(self._bind)
                sock.setblocking(False)
                with self._lock:
                    self._sock = sock
                beacon = 0
                while not self._halt.is_set():
                    now = time.monotonic()
                    if now >= beacon:
                        for addr in targets:
                            self._plain(addr, b"H", self._profile)
                        beacon = now + 1
                        self._rates = {k: v for k, v in self._rates.items() if now - v[0] < 2}
                        self._offers = {k: v for k, v in self._offers.items() if now < v[1]}
                        for peer, info in list(self._peers.items()):
                            if now - info[3] > 4:
                                del self._peers[peer]
                                self._offers.pop(peer, None)
                                self._publish()
                    for _ in range(32):
                        try:
                            cmd = self._commands.get_nowait()
                        except queue.Empty:
                            break
                        self._command(*cmd, now)
                    s = self._session
                    if s:
                        (self._play if s.match else self._handshake if s.rest is None else self._resting)(s, now)
                    wait = .015 if s else .1
                    if s and s.match:
                        wait = min(wait, max(0, s.next - time.monotonic()))
                    if not select.select([sock], [], [], wait)[0]:
                        continue
                    for _ in range(32):
                        try:
                            data, addr = sock.recvfrom(512)
                        except BlockingIOError:
                            break
                        except OSError as exc:
                            if getattr(exc, "winerror", None) in (10040, 10054):
                                continue
                            raise
                        try:
                            self._receive(data, addr, time.monotonic())
                        except (ValueError, struct.error):
                            continue
                    else:
                        self._halt.wait(.005)
        except (OSError, ValueError):
            self._emit("trouble", "private network unavailable")
        finally:
            self._halt.set()
            self._session = self._sock = None
            self._public = ()
