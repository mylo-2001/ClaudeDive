import os
from pathlib import Path
import socket
import statistics
import sys
import threading
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app/scripts"))
import battle_net as n
import battle_rules as r

n.INTRO = n.BETWEEN = 0  # the waits for the pictures have a test of their own


def wait(fn, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if result := fn():
            return result
        time.sleep(.005)
    raise AssertionError(f"timeout waiting for {fn}")


class Local(n.Lobby):
    _bind = ("127.0.0.1", 0)

    def __init__(self, name):
        self.log = []
        self.cut = self.impair = False
        self.change = lambda packet: packet
        self.held = []
        self.serial = 0
        self.targets = []
        super().__init__(name, dict(name=name, parts=dict.fromkeys(r.PARTS, 0), level=2),
                         lambda k, d: self.log.append((k, d, time.perf_counter(), threading.get_ident())))

    def _routes(self):
        return self.targets

    def _allowed(self, addr):
        return addr[0] == "127.0.0.1"

    def _send(self, addr, packet):
        assert addr[0] == "127.0.0.1" and len(packet) < 512
        if self.cut:
            return
        packet = self.change(packet)
        if self.impair and packet[4:5] in (b"D", b"S"):
            self.serial += 1
            if self.serial % 11 == 0:
                return
            # One frame of delay, longer every seventh, repeated every fifth.
            self.held.append((self.serial + (3 if self.serial % 7 == 0 else 1), packet))
            for due, raw in list(self.held):
                if due <= self.serial:
                    self.held.remove((due, raw))
                    super()._send(addr, raw)
                    if self.serial % 5 == 0:
                        super()._send(addr, raw)
            return
        super()._send(addr, packet)

    def seen(self, kind):
        return [v for k, v, _, _ in self.log.copy() if k == kind]

    def get(self, kind, timeout=5):
        return wait(lambda: self.seen(kind), timeout)[-1]


class Peers(unittest.TestCase):
    def setUp(self):
        self.a, self.b = Local("Host"), Local("Guest")
        for p in (self.a, self.b):
            self.assertIsNone(p._sock)
            self.addCleanup(p.stop)
            p.start()
            wait(lambda: p._sock)
        for p, q in ((self.a, self.b), (self.b, self.a)):
            p.targets.append(q._sock.getsockname())
            p._plain(p.targets[0], b"H", p._profile)
        for p in (self.a, self.b):
            wait(p.people)

    def offer(self):
        self.a.invite(self.a.people()[0]["id"])
        return self.b.get("invited")

    def connect(self):
        self.b.accept(self.offer())
        code = self.a.get("code")
        self.assertEqual(code, self.b.get("code"))
        self.assertTrue(len(code) == 4 and code.isdigit())
        self.a.confirm(True)
        time.sleep(.25)
        self.assertFalse(self.a.seen("ready") or self.b.seen("ready"))
        self.b.confirm(True)
        a, b = self.a.get("ready"), self.b.get("ready")
        self.assertEqual((a.side, b.side), (0, 1))
        self.assertEqual((a.seed, a.fighters), (b.seed, b.fighters))
        return a, b

    @unittest.skipUnless(os.getenv("BATTLE_FULL") == "1", "set BATTLE_FULL=1 for real-time match")
    def test_full(self):
        self.a.impair = self.b.impair = True
        a, b = self.connect()
        a.send(r.RIGHT | r.HIT)
        b.send(r.LEFT | r.HIT)
        wall, cpu = time.perf_counter(), time.process_time()
        winner = self.b.get("over", 100)
        self.assertIn(winner, (0, 1))
        self.assertEqual(winner, self.a.get("over"))
        elapsed = time.perf_counter() - wall
        usage = 100 * (time.process_time() - cpu) / elapsed
        host = {d[0].tick: (d, t) for k, d, t, _ in self.a.log if k == "state"}
        delays = []
        for k, d, t, _ in self.b.log:
            if k == "state":
                expected, sent = host[d[0].tick]
                self.assertEqual(expected, d)
                delays.append(1000 * (t - sent))
        self.assertAlmostEqual(elapsed, len(host) / r.RATE + .5, delta=2)
        print(f"full: {len(host)} ticks, {len(delays)} states, {elapsed:.2f}s, "
              f"{usage:.1f}% of one CPU, median {statistics.median(delays):.1f} ms, "
              f"p95 {sorted(delays)[int(.95*len(delays))]:.1f} ms")

    def test_waits_and_no_lasting_delay(self):
        n.INTRO = 1.6
        try:
            a, b = self.connect()
            b.send(r.RIGHT)  # held during the introduction, longer than the silence that would pause
            time.sleep(1.2)
            self.assertFalse(self.a.seen("state") or self.b.seen("state") or self.a.seen("paused") or self.b.seen("paused"))
            wait(lambda: self.b.seen("state"))
            wait(lambda: self.b.seen("state")[-1][0].tick > 20)
            b.send(0)
            at = self.b._session.state.tick
            wait(lambda: self.a._session.state.tick > at + 25)
            xs = [s.players[1].x for s, _ in self.a.seen("state")]
            last = max(i for i in range(1, len(xs)) if xs[i] != xs[i - 1])
            self.assertLess(last - at, 12)  # the friend stops within a few steps, also after the long wait
        finally:
            n.INTRO = 0

    def finish(self, winner=0):
        """Ends the running match at once on the side of the referee."""
        s = self.a._session
        real = r.step
        try:
            r.step = lambda state, keys: (n.rules.replace(state, tick=2 * r.ROUND_TICKS, wins=(0, 2) if winner else (2, 0), drops=(), winner=winner), [])
            wait(lambda: self.a.seen("over") and self.b.seen("over"))
        finally:
            r.step = real
        return s

    def test_rematch(self):
        a, b = self.connect()
        self.assertTrue(a.friend and a.friend == b.friend)
        seeds = [a.seed]
        for game in range(2, 5):
            self.finish(game % 2)
            self.assertEqual(self.a.seen("over")[-1], self.b.seen("over")[-1])
            for p in (self.a, self.b):
                p.log.clear()
            time.sleep(.7)
            self.assertFalse(self.a.seen("ready") or self.b.seen("ready"))  # nobody starts alone
            first, second = (self.a, self.b) if game % 2 else (self.b, self.a)
            first.confirm(True)
            second.get("wants")
            time.sleep(.4)
            self.assertFalse(self.a.seen("ready") or self.b.seen("ready"))
            second.confirm(True)
            a, b = self.a.get("ready"), self.b.get("ready")
            self.assertEqual((a.seed, a.side, b.side), (b.seed, 0, 1))
            seeds.append(a.seed)
            wait(lambda: self.a.seen("state") and self.b.seen("state") and self.b.seen("state")[-1][0].tick > 5)
        self.assertEqual(len(set(seeds)), 4)
        self.finish()
        self.a.stop()
        self.b.get("left", 6)

    def test_friend_is_hidden(self):
        sent, real = [], self.a.change
        self.a.change = lambda p: sent.append(p) or real(p)
        self.connect()
        self.assertTrue(any(p[4:5] == b"F" for p in sent))
        public = n._public(self.a._who).to_bytes(256, "big")
        self.assertFalse(any(self.a._who in p or public[:32] in p for p in sent))

    def test_nothing_about_us_before_both_agree(self):
        sent, real = [], self.a.change
        self.a.change = lambda p: sent.append(p[4:5]) or real(p)
        self.a._sign = lambda data: b"x" * n.crown.SIZE
        self.b.accept(self.offer())
        self.a.get("code"), self.b.get("code")
        self.a.confirm(True)
        time.sleep(.6)
        self.assertFalse({b"F", b"G", b"L"} & set(sent))
        self.b.confirm(True)
        self.a.get("ready")
        self.assertTrue({b"F", b"G", b"L"} <= set(sent))

    def test_nobody_can_play_a_friend(self):
        """Somebody who met both of us knows our public numbers, and still cannot show the proof."""
        thief, known = self.b, n._public(b"A" * 32)  # the public number of the friend, seen earlier
        pub = n._public
        n._public = lambda secret: known if secret == thief._who else pub(secret)
        self.addCleanup(setattr, n, "_public", pub)
        self.b.accept(self.offer())
        self.a.get("code"), self.b.get("code")
        self.a.confirm(True), self.b.confirm(True)
        time.sleep(1.2)
        self.assertFalse(self.a.seen("ready"))
        self.assertIsNone(self.a._session.friend)

    def test_crown(self):
        fake = lambda data: n._hash(data) * 8
        real, n.crown.good = n.crown.good, lambda sign, data: sign == fake(data)
        try:
            for p in (self.a, self.b):
                p._fighter = r.check(dict(p._fighter, parts=dict.fromkeys(r.PARTS, 31)))
            self.a._sign = fake  # the host can prove it, the guest only says so
            a, b = self.connect()
            self.assertEqual(set(a.fighters[0]["parts"].values()), {31})
            self.assertEqual(set(a.fighters[1]["parts"].values()), {0})
        finally:
            n.crown.good = real

    def test_hand_over(self):
        who = self.offer()
        take = self.b.hand(who)
        c = Local("Later")
        c._take = take
        c._bind = ("127.0.0.1", 0)
        self.assertEqual(set(take), {"id", "peer", "addr", "name", "level", "token"})
        c.targets = list(self.b.targets)
        self.addCleanup(c.stop)
        c.start()
        wait(lambda: c._sock)
        self.assertEqual(c._id.hex(), take["id"])
        self.assertIn(bytes.fromhex(who), c._offers)

    def test_refusal(self):
        self.b.refuse(self.offer())
        self.a.get("refused")
        self.assertFalse(self.a.seen("code"))

    def test_middle_changes_reveal(self):
        def replace(packet):
            if packet[4:5] == b"P":
                return packet[:37] + pow(2, 2222, n._P).to_bytes(256, "big") + packet[293:]
            return packet
        self.a.change = replace
        self.b.accept(self.offer())
        self.assertEqual(self.b.get("trouble"), "commitment mismatch")
        self.assertFalse(self.b.seen("code") or self.a.seen("ready"))

    def test_confirmation_and_tamper(self):
        self.b.accept(self.offer())
        self.a.get("code")
        self.b.get("code")
        self.a.confirm(True)
        wait(lambda: self.b._session.other)
        # Even a key holder cannot substitute an input packet for confirmation.
        self.b._signed(self.b._session, b"D", n._INPUT.pack(4, 1, 0, 0, 0))
        time.sleep(.1)
        self.assertFalse(self.a.seen("ready"))
        self.b.confirm(False)
        self.a.get("refused")
        self.assertFalse(self.a.seen("ready"))

    def test_bad_tags_and_handshake_loss(self):
        lost = set()
        def damage(packet):
            kind = packet[4:5]
            if kind in (b"A", b"C", b"P", b"Y") and kind not in lost:
                lost.add(kind)
                return b""
            if kind == b"D":
                return packet[:-1] + bytes([packet[-1] ^ 1])
            return packet
        self.b.change = damage
        self.connect()
        self.a.get("paused")
        self.assertEqual(lost, {b"A", b"C", b"P", b"Y"})
        self.b.change = lambda p: p
        self.a.get("back")

    def test_invite_limit(self):
        for i in range(8):
            peer = bytes([i]) * 16
            for kind, body in ((b"H", self.b._profile), (b"I", os.urandom(16) + self.a._id)):
                self.b._send(self.a._sock.getsockname(), n._HEADER.pack(n._MAGIC, kind, peer) + body)
        wait(lambda: len(self.a.people()) == 9)
        self.assertEqual(len(self.a.seen("invited")), 4)
        self.assertEqual(len(self.a._offers), 4)

    def test_loss(self):
        self.a.impair = self.b.impair = True
        a, b = self.connect()
        start, cpu = time.perf_counter(), time.process_time()
        a.send(r.RIGHT | r.HIT)
        b.send(r.LEFT | r.HIT)
        wait(lambda: len(self.b.seen("state")) >= 48)
        wall = time.perf_counter() - start
        usage = (time.process_time() - cpu) * 100 / wall
        host = {d[0].tick: (*d, t) for k, d, t, _ in self.a.log.copy() if k == "state"}
        guest = [(d, t) for k, d, t, _ in self.b.log.copy() if k == "state"]
        ticks = [s.tick for (s, e), t in guest]
        self.assertEqual(ticks, sorted(set(ticks)))
        self.assertGreater(ticks[-1], len(ticks))
        self.assertTrue(any(s.players[1].x < 820 for (s, e), t in guest))
        delays = []
        for (s, events), arrival in guest:
            expected, actions, sent = host[s.tick]
            self.assertEqual((s, events), (expected, actions))
            delays.append(1000 * (arrival - sent))
        print(f"loopback: {len(delays)} states, {wall:.2f}s, {usage:.1f}% of one CPU, "
              f"median {statistics.median(delays):.1f} ms, p95 {sorted(delays)[int(.95*len(delays))]:.1f} ms")
        self.assertTrue(all(tid == self.b._thread.ident for _, _, _, tid in self.b.log))
        b.stop()
        self.assertIsNone(self.a.get("over"))
        self.a.stop()
        self.assertIsNone(self.a._sock)
        self.assertFalse(self.a._thread.is_alive())

    def test_pause_resume_and_disconnect(self):
        self.connect()
        self.a.cut = self.b.cut = True
        self.a.get("paused")
        self.b.get("paused")
        self.a.cut = self.b.cut = False
        self.a.get("back")
        self.b.get("back")
        self.b.stop()
        wait(lambda: len(self.a.seen("paused")) == 2)
        start = time.monotonic()
        self.assertIsNone(self.a.get("over"))
        self.assertAlmostEqual(time.monotonic() - start, 3, delta=.25)

    def test_hostile(self):
        self.connect()
        addr = self.a._sock.getsockname()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.1", 0))
            for size in (0, 1, 511, 512, 65000):
                sock.sendto(os.urandom(size), addr)
            for i in range(600):
                sock.sendto(n._HEADER.pack(n._MAGIC, b"H", os.urandom(16)) + bytes(66), addr)
        time.sleep(.1)
        self.assertEqual(len(self.a.people()), 1)
        self.assertLessEqual(self.a._rates["127.0.0.1"][1], 120)
        self.assertFalse(self.a.seen("trouble"))
        self.assertTrue(self.a._thread.is_alive())


class Protocol(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(n._P.bit_length(), 2048)
        public = lambda x: pow(2, x, n._P).to_bytes(256, "big")
        a, b = public(12345), public(67890)
        left = n._derive(b"context", 0, 12345, a, b)
        right = n._derive(b"context", 1, 67890, b, a)
        self.assertEqual(left, (right[1], right[0], *right[2:4], right[5], right[4], right[6]))
        self.assertNotEqual(left[0], left[1])
        for bad in (0, 1, n._P-1, n._P, n._P-2):
            with self.assertRaises(ValueError):
                n._derive(b"context", 0, 12345, a, bad.to_bytes(256, "big"))

    def test_two_independent_middle_sessions(self):
        # A relay that commits its own keys on both legs gets different codes.
        pub = lambda x: pow(2, x, n._P).to_bytes(256, "big")
        host = n._derive(b"demo", 0, 1111, pub(1111), pub(2222))
        guest = n._derive(b"demo", 1, 3333, pub(3333), pub(4444))
        self.assertNotEqual(host[2], guest[2])
        self.assertNotEqual(host[0], guest[1])

    def test_subnets(self):
        from unittest.mock import patch
        addrs = [(socket.inet_aton(a), socket.inet_aton("255.255.255.0"))
                 for a in ("10.0.1.3", "172.16.1.2", "192.168.3.8", "203.0.113.1", "127.0.0.1")]
        with patch.object(n, "_interfaces", return_value=addrs):
            p = Local("Test")
            self.assertEqual(len(n.Lobby._routes(p)), 3)
            for address in ("10.0.2.1", "192.168.3.255", "127.0.0.1", "203.0.113.1"):
                self.assertFalse(n.Lobby._allowed(p, (address, n.PORT)))
            self.assertTrue(n.Lobby._allowed(p, ("10.0.1.5", n.PORT)))

    def test_snapshot(self):
        data = n._snapshot(r.State(1), [("dash", 0, 50, 0, -1)])
        self.assertEqual(n._read_snapshot(data)[1][0][-1], -1)
        with self.assertRaises(ValueError):
            n._read_snapshot(data[:-1] + b"x")
