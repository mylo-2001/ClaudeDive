"""Two claps start the listening. Shared by voice.py on Windows and ear.py elsewhere; it only counts how loud and how sudden, and keeps no sound."""
from __future__ import annotations

from collections import deque

import numpy as np


class Claps:
    """Finds claps: very sudden, bright and short. Speech and music are longer or softer at the start."""

    def __init__(self):
        self.hist = deque([50.0] * 30, 30)  # loudness of the last 0.3 s
        self.wait, self.first, self.cand = 0, 0.0, None

    def feed(self, f: np.ndarray, now: float) -> int:
        """0 nothing, 1 one clap (certain only after 0.7 s), 2 two claps."""
        x = f.astype(np.float32)
        peak, rms = float(np.abs(x).max()), float(np.sqrt((x * x).mean()) + 1)
        base = float(np.median(self.hist))
        if self.cand:  # a clap must have died away 90 ms later
            at, top = self.cand
            if now - at >= 0.09:
                self.cand = None
                if rms < top * 0.22:
                    if self.first and 0.13 < at - self.first < 0.7:
                        self.first, self.wait = 0.0, 0
                        self.hist.append(rms)
                        return 2
                    self.first, self.top = at, top
        elif rms > 1500 and peak > 5000 and rms > base * 9:
            bright = float(np.abs(np.diff(x)).mean() / (np.abs(x).mean() + 1))
            if bright > 0.28:
                self.cand = (now, rms)
        elif self.first and now - self.first > 0.12 and rms > self.top * 0.07:
            self.first = 0.0  # sound goes on after it: it was the first letter of a word, not a clap
        self.hist.append(rms)
        if self.first and now - self.first > 0.8:
            self.first = 0.0
            return 1
        return 0
