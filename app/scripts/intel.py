"""Macs with an Intel processor: reads speech with CTranslate2, because whisper.cpp is not offered ready-made for them. The same Whisper model, small.
Only numpy and ctranslate2 are needed: the picture of the sound and the letters are made here."""
from __future__ import annotations

from pathlib import Path

import numpy as np

RATE, WINDOW, HOP, FRAMES, BANDS = 16000, 400, 160, 3000, 80
KEPT: dict = {}


def bands() -> np.ndarray:
    """80 bands of hearing over the 201 tones of a window (the scale of Slaney, as Whisper was taught)."""
    line, step = 1000 / (200 / 3), np.log(6.4) / 27
    mel = np.linspace(0, line + np.log(RATE / 2 / 1000) / step, BANDS + 2)
    hz = np.where(mel < line, mel * 200 / 3, 1000 * np.exp(step * (mel - line)))
    tones = np.linspace(0, RATE / 2, WINDOW // 2 + 1)
    up, down = (tones - hz[:-2, None]) / np.diff(hz)[:-1, None], (hz[2:, None] - tones) / np.diff(hz)[1:, None]
    return (np.maximum(0, np.minimum(up, down)) * (2 / (hz[2:] - hz[:-2]))[:, None]).astype(np.float32)


def picture(x: np.ndarray) -> np.ndarray:
    """The sound as Whisper sees it: 80 bands, 100 columns a second, 30 seconds."""
    x = np.pad(x[:RATE * 30].astype(np.float32), (0, max(0, RATE * 30 - len(x))))
    x = np.pad(x, WINDOW // 2, mode="reflect")
    cut = np.lib.stride_tricks.sliding_window_view(x, WINDOW)[::HOP][:FRAMES]
    power = np.abs(np.fft.rfft(cut * np.hanning(WINDOW + 1)[:-1].astype(np.float32), axis=1)) ** 2
    m = np.log10(np.maximum(bands() @ power.T, 1e-10))
    return ((np.maximum(m, m.max() - 8) + 4) / 4).astype(np.float32)


def letters() -> dict[str, int]:
    """The model writes bytes as printable signs; this turns them back."""
    own = [*range(33, 127), *range(161, 173), *range(174, 256)]
    rest = [b for b in range(256) if b not in own]
    return {**{chr(b): b for b in own}, **{chr(256 + i): b for i, b in enumerate(rest)}}


def text(tokens: list[str]) -> str:
    back = letters()
    return bytes(back[c] for t in tokens if not t.startswith("<|") for c in t if c in back).decode("utf-8", "replace").strip()


def load(at: Path):
    """The model, once: before the first sentence is over, or that one would wait for it."""
    import os

    import ctranslate2
    if at not in KEPT:
        KEPT[at] = ctranslate2.models.Whisper(str(at), device="cpu", compute_type="int8", intra_threads=max(1, min(6, (os.cpu_count() or 4) - 1)))
    return KEPT[at]


def read(x: np.ndarray, at: Path, language: str, noise=lambda t: False) -> list:
    """The words of each half minute, and then how sure the model is of each."""
    import ctranslate2
    m, out, sure = load(at), [], []
    for i in range(0, len(x), RATE * 30):
        see = ctranslate2.StorageView.from_array(np.ascontiguousarray(picture(x[i:i + RATE * 30])[None]))
        tongue = f"<|{language}|>" if language != "auto" else m.detect_language(see)[0][0][0]
        r = m.generate(see, [["<|startoftranscript|>", tongue, "<|transcribe|>", "<|notimestamps|>"]], beam_size=1, max_length=224, return_scores=True)
        words = text(r[0].sequences[0])
        out.append(words)
        if not noise(words.strip()):
            sure.append(float(np.exp(r[0].scores[0])) if r[0].scores else 0.0)
    return out + sure
