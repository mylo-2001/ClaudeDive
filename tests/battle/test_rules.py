import dataclasses
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app/scripts"))
import battle_rules as r


def fighter(name="A", rank=1):
    return dict(name=name, level=rank, parts=dict.fromkeys(r.PARTS, 0))


class Rules(unittest.TestCase):
    def test_check(self):
        f = fighter("Νίκη 2")
        self.assertEqual(r.check(f), f)
        for name in ("", "a" * 17, "<svg>", "../x", "a.com", "10.0.0.1",
                     "a@b", "abc\n", "a\x00b", "file:x", "a\\b", "abc\u202e"):
            with self.assertRaises(ValueError):
                r.check(fighter(name))
        for bad in (None, [], {}, dict(f, url=""), dict(f, level=True), fighter(rank=0),
                    dict(f, parts={}), dict(f, parts=dict(f["parts"], hat=False)),
                    dict(f, parts=dict(f["parts"], body=32)), dict(f, parts=dict(f["parts"], x=0))):
            with self.assertRaises(ValueError):
                r.check(bad)

    def test_progress(self):
        self.assertEqual(r.level(105), (2, 5, 100))
        self.assertGreater(r.reward("win", False), r.reward("loss", False))
        self.assertGreater(r.reward("loss", False), 0)
        self.assertGreater(r.reward("loss", True), r.reward("loss", False))
        with self.assertRaises(ValueError):
            r.reward("disconnect", False)

    def test_replay(self):
        f = fighter()
        g = fighter("B", 999)
        g["parts"]["weapon"] = 31
        state = r.new(42, f, g)
        replay = r.new(42, g, f)
        digest = hashlib.sha256()
        for _ in range(2700):
            keys = r.bot(state, 0, 3, 5), r.bot(state, 1, 2, 99)
            old = r.pack(state)
            next_state, events = r.step(state, keys)
            self.assertEqual(old, r.pack(state))
            replay, repeated = r.step(r.unpack(r.pack(replay)), keys)
            self.assertEqual((next_state, events), (replay, repeated))
            state = next_state
            digest.update(r.pack(state))
            if state.winner != -1:
                break
        self.assertIn(state.tick, (1800, 2700))
        self.assertEqual(events[-1][0], "win")
        self.assertEqual(r.step(state, (0, 0)), (state, []))
        self.assertEqual(digest.hexdigest(), "26cdd3f05a304c47bfad1f050285e058ad182b4c9d52cbc768c8cff4c7325438")

    def test_limits(self):
        for seed in range(6):
            state = r.new(seed, fighter(), fighter())
            for i in range(2700):
                keys = (0, 0) if seed == 0 else (r.bot(state, 0, seed % 3 + 1, seed), i % 64)
                state, events = r.step(state, keys)
                self.assertEqual(r.unpack(r.pack(state)), state)
                if state.winner >= 0:
                    break
            self.assertEqual(max(state.wins), 2)
            self.assertIn(state.tick, (1800, 2700))
        for bad in (True, -1, 64, 1.0):
            with self.assertRaises(ValueError):
                r.step(state, (0, bad))
        for data in (b"", bytes(r.SIZE), r.pack(state) + b"x", b"!" * r.SIZE):
            with self.assertRaises(ValueError):
                r.unpack(data)

    def test_duel(self):
        pair = (r.Player(500, 1), r.Player(520, -1))
        s = r.State(1, players=pair)
        traded, _ = r.step(s, (r.HIT, r.HIT))
        self.assertEqual([p.score for p in traded.players], [2, 2])
        _, events = r.step(s, (r.DASH, r.HIT))
        self.assertEqual([e[0] for e in events], ["dash", "block"])
        self.assertGreater(traded.players[1].stun, 0)
        apart = traded
        for _ in range(9):
            apart, _ = r.step(apart, (r.HIT, r.HIT))
        self.assertGreater(apart.players[1].x - apart.players[0].x, 95)  # pushed out of reach
        for _ in range(40):  # a key that stays down is one blow, not many
            apart, _ = r.step(dataclasses.replace(apart, players=(dataclasses.replace(apart.players[0], x=400), dataclasses.replace(apart.players[1], x=470))), (r.HIT, 0))
        self.assertLessEqual(apart.players[0].score, 4)
        near = r.State(1, players=(r.Player(5, 1), r.Player(8, -1)))
        near, _ = r.step(near, (0, 0))
        self.assertEqual([p.x for p in near.players], [0, 63])  # bodies keep their room, also at the wall
        for _ in range(3):
            s, _ = r.step(dataclasses.replace(s, drops=((500, 10),)), (0, 0))
        s, events = r.step(s, (r.SPECIAL, r.JUMP))
        self.assertEqual([e[0] for e in events], ["jump", "special", "hit"])
        self.assertEqual(s.players[0].charge, 0)
