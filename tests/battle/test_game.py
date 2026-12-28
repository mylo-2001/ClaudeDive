"""The whole game without its window: two people, a match, the score between them, a rematch, and the same friend on another day."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from test_net import Local, n, r, wait

import battle


class Side:
    def __init__(self, folder, name):
        self.file, self.said = Path(folder) / name / "battle.json", []
        self.file.parent.mkdir(exist_ok=True)
        if not self.file.exists():
            self.file.write_text(json.dumps({"name": name}), encoding="utf-8")
        self.on(lambda: setattr(self, "game", battle.Game(self.said.append)))

    def on(self, do):
        battle.SAVE = self.file
        return do()

    def seen(self, k):
        return [x for x in self.said if x["k"] == k]


class Net(Local):
    def __init__(self, name, fighter, on, sign=None, take=None, who=None):
        super().__init__(name)
        self._who, self._on = who, on


class Together(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.real, n.Lobby = n.Lobby, Net
        self.save = battle.SAVE
        self.addCleanup(lambda: (setattr(n, "Lobby", self.real), setattr(battle, "SAVE", self.save)))

    def until(self, sides, what):
        end = time.monotonic() + 8
        while not what():
            self.assertLess(time.monotonic(), end, [x.said[-3:] for x in sides])
            for x in sides:
                x.on(x.game.turn)

    def evening(self, sides, winners):
        a, b = sides
        for x in sides:
            x.game.hear({"k": "lan", "on": True})
            wait(lambda x=x: x.game.lobby._sock)
            self.addCleanup(x.game.lobby.stop)
        for p, q in ((a.game.lobby, b.game.lobby), (b.game.lobby, a.game.lobby)):
            p.targets.append(q._sock.getsockname())
        self.until(sides, lambda: a.game.lobby.people() and b.game.lobby.people())
        a.game.hear({"k": "invite", "id": a.game.lobby.people()[0]["id"]})
        self.until(sides, lambda: b.seen("invited"))
        b.game.hear({"k": "accept", "id": b.seen("invited")[-1]["id"]})
        self.until(sides, lambda: a.seen("code") and b.seen("code"))
        for x in sides:
            x.game.hear({"k": "confirm", "yes": True})
        for i, w in enumerate(winners):
            self.until(sides, lambda i=i: len(a.seen("ready")) > i and len(b.seen("ready")) > i)
            step = r.step
            r.step = lambda s, k, w=w: (n.rules.replace(s, tick=2 * r.ROUND_TICKS, wins=(0, 2) if w else (2, 0), drops=(), winner=w), [])
            try:
                self.until(sides, lambda i=i: len(a.seen("over")) > i and len(b.seen("over")) > i)
            finally:
                r.step = step
            if i + 1 < len(winners):
                a.game.hear({"k": "again"})
                self.until(sides, lambda: b.seen("wants"))
                b.game.hear({"k": "again"})
        a.game.hear({"k": "leave"})
        self.until(sides, lambda: b.seen("left"))
        b.game.hear({"k": "leave"})

    def test_scores_stay(self):
        a, b = Side(self.dir.name, "Nikos"), Side(self.dir.name, "Eleni")
        self.evening((a, b), (0, 0, 1))
        self.assertEqual([x["record"] for x in a.seen("ready")], [[0, 0], [1, 0], [2, 0]])
        self.assertEqual([x["record"] for x in b.seen("over")], [[0, 1], [0, 2], [1, 2]])
        # another day, the other one asks, under a new name
        a, b = Side(self.dir.name, "Nikos"), Side(self.dir.name, "Eleni")
        a.game.me["name"] = "Nikolas"
        self.evening((b, a), (0,))
        self.assertEqual(b.seen("scores")[0]["all"], [["Nikos", 1, 2]])
        self.assertEqual((b.seen("ready")[0]["record"], a.seen("ready")[0]["record"]), ([1, 2], [2, 1]))
        self.assertEqual((b.seen("over")[0]["record"], a.seen("over")[0]["record"]), ([2, 2], [2, 2]))
        kept = json.loads(b.file.read_text(encoding="utf-8"))["friends"]
        self.assertEqual([(f["won"], f["lost"]) for f in kept.values()], [(2, 2)])

    def test_damaged_file(self):
        self.assertEqual(battle.friends_of({"x": 1, "a" * 32: {"won": -1, "lost": 0}, "b" * 32: {"won": True, "lost": 0}, "c" * 32: {"name": "<b>Io</b>", "won": 1, "lost": 0}}),
                         {"c" * 32: {"name": "bIob", "won": 1, "lost": 0, "day": ""}})


if __name__ == "__main__":
    unittest.main()
