"""Linux: what ClaudeDive draws on the screen is made of a terminal. Drops of characters, dark plates with a thin line, a block that blinks, fine lines of an old screen.
The shapes, the ways and the times are those of Windows; only the material differs, as glass does on a Mac."""
from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ON = sys.platform.startswith("linux") or os.environ.get("CLAUDEDIVE_MATERIAL") == "terminal"
BACK, TEXT, DIM, TEAL = (13, 20, 22), (223, 231, 228), (142, 163, 159), (94, 214, 190)
ROWS = " .:-=+*#%@"
CELL = 6, 10


@lru_cache(1)
def mono() -> str:
    """A bold font with letters of one width that has Greek; without one, the font of everything else."""
    row = [f"/usr/share/fonts/{x}" for x in ("truetype/dejavu/DejaVuSansMono-Bold.ttf", "TTF/DejaVuSansMono-Bold.ttf", "dejavu/DejaVuSansMono-Bold.ttf", "dejavu-sans-mono-fonts/DejaVuSansMono-Bold.ttf", "truetype/noto/NotoSansMono-Bold.ttf", "noto/NotoSansMono-Bold.ttf", "truetype/ubuntu/UbuntuMono-B.ttf", "truetype/liberation/LiberationMono-Bold.ttf", "liberation-mono/LiberationMono-Bold.ttf")]
    row.append(os.path.expandvars(r"%WINDIR%\Fonts\consolab.ttf"))
    import fx
    return next((x for x in row if Path(x).is_file()), fx.FONT)


@lru_cache(4)
def signs(k: int = 1) -> np.ndarray:
    """The characters from empty to full, one under the other."""
    w, h = CELL[0] * k, CELL[1] * k
    font, out = ImageFont.truetype(mono(), h * 4), []
    for s in ROWS:
        im = Image.new("L", (w * 4, h * 4))
        ImageDraw.Draw(im).text((w * 2, h * 2), s, font=font, fill=255, anchor="mm")
        out.append(np.asarray(im.resize((w, h), Image.Resampling.BOX), np.float32) / 255)
    return np.stack(out)


def drop(rgb: np.ndarray, a: np.ndarray, cover: np.ndarray, t: float, free: np.ndarray | None = None, k: int = 1, alone: bool = False) -> None:
    """The liquid inside cover turns into characters: the lighter it is, the fuller the character. free: where none may stand, because the three dots are there. alone: nothing lies under it. In place, colours premultiplied."""
    set_ = signs(k)
    (cw, ch), (h, w) = (CELL[0] * k, CELL[1] * k), cover.shape
    ny, nx = -(-h // ch), -(-w // cw)
    if alone and h % ch + w % cw:  # whole characters only; the last thin strip has no water in it
        h, w = h // ch * ch, w // cw * cw
        rgb[h:], rgb[:, w:] = 0, 0
        a[h:], a[:, w:] = 0, 0
        rgb, a, cover, ny, nx = rgb[:h, :w], a[:h, :w], cover[:h, :w], h // ch, w // cw
    big = np.zeros((ny * ch, nx * cw, 4), np.float32)
    big[:h, :w, :3], big[:h, :w, 3] = rgb, cover
    cell = big.reshape(ny, ch, nx, cw, 4).mean((1, 3))
    full = cell[..., 3]
    light = cell[..., :3].max(-1)
    yy, xx = np.mgrid[0:ny, 0:nx]
    wave = .1 * np.sin(xx * .9 + yy * 1.3 - t * 5)  # the characters change as the light runs through them
    which = np.clip((np.clip(light, 0, 1) ** 1.6 + wave) * (len(ROWS) - 1), 2, len(ROWS) - 1).astype(int)
    which = np.where(full < .3, 0, which)
    ink = set_[which].transpose(0, 2, 1, 3).reshape(ny * ch, nx * cw)[:h, :w, None]
    if alone:
        tone = cell[..., :3] / np.maximum(full, 1e-3)[..., None]
        low = np.asarray(BACK, np.float32) / 255 * .78 + tone * .22
        high = np.clip(tone * 1.25 + .1, 0, 1)
        wide = lambda x: np.repeat(np.repeat(x.astype(np.float32), ch, 0), cw, 1)
        low, high = wide(low), wide(high)
        rgb[:] = (low + (high - low) * ink) * a[..., None]
        return
    if free is not None:
        ink = np.where(free[..., None], 0, ink)
    color = rgb / np.maximum(a, 1e-3)[..., None]
    base = np.asarray(BACK, np.float32) / 255
    made = base * .78 + color * .22
    made = made + (np.clip(color * 1.25 + .1, 0, 1) - made) * ink
    c = cover[..., None]
    rgb *= 0 if alone else 1 - c
    rgb += made * c


def plate(d, box, line, wide: float, k: float = 1) -> None:
    """A dark plate with a thin line: the pill of the terminal."""
    d.rounded_rectangle(box, 5 * k, fill=(*BACK, 244), outline=(*line, 255), width=max(1, round(wide)))


def bars(d, x: float, y: float, z: float, seen: float, now: float, still: bool, color) -> None:
    """The voice as five columns that go up by whole steps. x: their right end."""
    import math
    for i in range(5):
        high = 1 + (0 if still else round(min(1, seen * 1.4) * (3 + 2 * math.sin(now * 9 + i * 1.9))))
        for s in range(max(1, high)):
            b = x - (5 - i) * 4.4 * z, y + (6 - s * 3) * z
            d.rectangle((b[0], b[1] - 2 * z, b[0] + 3 * z, b[1]), fill=color)


def scan(rgb: np.ndarray, alpha: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The fine lines of an old screen over what is drawn."""
    dark = np.ones(len(alpha), np.float32)
    dark[::3] = .84
    return rgb * dark[:, None, None], alpha


def lines(im: Image.Image) -> Image.Image:
    """The same fine lines over a finished picture whose colours are multiplied by alpha."""
    dark = Image.new("L", (1, im.height), 255)
    dark.putdata([214 if y % 3 == 0 else 255 for y in range(im.height)])
    dark = dark.resize(im.size)
    from PIL import ImageChops
    *rgb, a = im.split()
    return Image.merge("RGBA", (*(ImageChops.multiply(x, dark) for x in rgb), a))


def dress(scale: float) -> None:
    """Every window drawn in this program gets the small corners of a terminal. Called once, by fx."""
    real, most = ImageDraw.ImageDraw.rounded_rectangle, max(8, round(10 * scale))

    def small(self, xy, radius=0, *a, **k):
        return real(self, xy, min(radius, most), *a, **k)
    ImageDraw.ImageDraw.rounded_rectangle = small
