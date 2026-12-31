"""Linux and Mac: what ClaudeDive shows on the screen while it works, drawn by the same files as on Windows. Each is a small process of its own and ends when its input ends.
    shows.py arrow    {"at": [x, y]} per line; "there" comes back when the pointer has arrived
    shows.py marks    one line {"marks": [{"kind": "circle|box|arrow|text", "at": [...], "text": "..."}], "for": seconds}
    shows.py gauge    rows of limits.row(); "stop" or "go" comes back
    shows.py hole     {"say", "at", "pic", "mood"} per line: the porthole of a job in the hidden browser
    shows.py player   one line with the pictures and steps of /replay
    shows.py center   the facts of /control per line; the command that was pressed comes back
Places come as the system counts them: pixels on X11, points on the Mac. Here everything is in pixels."""
from __future__ import annotations

import json
import queue
import subprocess
import sys
import threading
import time

import waves
from center import END, rows, shape

MAC = sys.platform == "darwin"


def arrow() -> None:
    import fx
    import numpy as np
    import veil
    from pointer import Pointer
    k, still, q, at, when, looks = veil.scale(), fx.calm(), rows(), None, 0.0, {}
    n, tx, ty = round(56 * k), 95 * k, 55 * k
    body, ring = fx.Layer(round(190 * k), round(110 * k)), fx.Layer(n, n)
    yy, xx = np.mgrid[0:n, 0:n]
    far, clay, x = np.hypot(xx - n / 2, yy - n / 2), np.array((217, 119, 87), np.float32) / 255, None
    while True:
        if x is None:
            x = q.get()
        if x is END:
            return
        px, py = (v * (k if MAC else 1) for v in x["at"])
        p = fx.cursor()
        x0, y0 = at if at and time.time() - when < 4 else (p.x, p.y)  # after a pause it comes from the person's mouse again
        _, _, right, low = fx.monitor(px, py)
        side = px + 82 * k > right, py + 46 * k > low
        if side not in looks:
            looks[side] = Pointer.picture(k, *side)
        rgb, alpha = looks[side]
        born, long = time.time(), 0 if still else min(.32, .12 + float(np.hypot(px - x0, py - y0)) / 4000) * 3 / max(1.0, float(x.get("pace") or 3))
        while (t := time.time() - born) < long:
            e = fx.ease(t / long)
            body.put(rgb, alpha, round(x0 + (px - x0) * e - tx), round(y0 + (py - y0) * e - ty))
            time.sleep(1 / 90)
        body.put(rgb, alpha, round(px - tx), round(py - ty))
        print("there", flush=True)
        at, born, x = (px, py), time.time(), None
        while (t := time.time() - born) < 1.7 and x is None:
            if t < .4 and not still:
                a = np.clip(1.6 * k - np.abs(far - (6 + 18 * fx.ease(t / .4)) * k), 0, 1) * (1 - t / .4)
                ring.put(clay * a[..., None], a, round(px - n / 2), round(py - n / 2))
            elif t >= .4:
                ring.hide()
            if t > 1.4:
                body.put(rgb, alpha, round(px - tx), round(py - ty), 1 - (t - 1.4) / .3)
            try:
                x = q.get(timeout=1 / 60)
            except queue.Empty:
                pass
        ring.hide()
        when = time.time()
        if x is None:
            body.hide()


def marks() -> None:
    import fx
    import numpy as np
    import veil
    from PIL import Image
    q, still = rows(), fx.calm()
    o = q.get()
    if o is END:
        return
    k = veil.scale() if MAC else 1.0  # drawn in points, shown in pixels
    whole = fx.screen()
    fx.screen = lambda: tuple(round(v / k) for v in whole)
    some, area = fx.plan(o["marks"])
    layer = fx.Layer(round(area[2] * k), round(area[3] * k))

    def picture(part: float) -> tuple:
        im = fx.paint(some, area, part)
        a = np.asarray(im if k == 1 else im.resize((layer.w, layer.h), Image.Resampling.LANCZOS), np.float32) / 255
        return a[..., :3] * a[..., 3:], a[..., 3]
    x, y, born = round(area[0] * k), round(area[1] * k), time.time()
    while not still and (part := (time.time() - born) / .7) < 1:
        layer.put(*picture(max(.01, part)), x, y)
        time.sleep(.004)
    full = picture(1)
    layer.put(*full, x, y)
    seen = 1.0
    while time.time() - born < o["for"]:
        new = None
        while not q.empty() and new is not END:  # {"move": [right, down], "see": true}: its window was moved, or lies under another one
            new = q.get()
        if new is END or new and "move" not in new:
            break
        if new:
            x, y, seen = round((area[0] + new["move"][0]) * k), round((area[1] + new["move"][1]) * k), 1.0 if new.get("see", True) else 0.0
            layer.put(*full, x, y, seen)
        layer.pump()
        time.sleep(.02)
    for i in range(0 if still or not seen else 12):
        layer.put(*full, x, y, 1 - (i + 1) / 12)
        time.sleep(.014)
    layer.close()


def gauge() -> None:
    import fx
    import veil
    from limits import E, W, Gauge
    q, p = rows(), fx.cursor()
    x1, y1, x2, _ = veil.work_area(p.x, p.y)
    g, born, left = Gauge(veil.scale(), fx.calm()), 0.0, 0.0
    X, Y = round(x2 - (W + E + 18) * g.k), round(y1 + (18 - E) * g.k)
    at = lambda x, y: next((n for n, (a, b, c, d) in g.boxes().items() if a <= x / g.k - E <= c and b <= y / g.k - E <= d), "")
    while True:
        now = time.time()
        while not q.empty():
            if (x := q.get()) is END:
                return
            g.o, born = x, born or now
        if not g.o:
            time.sleep(.05)
            continue
        if now > g.o["until"]:
            left = left or now
        p = fx.cursor()
        g.over = at(p.x - X, p.y - Y)
        while g.layer.events:
            kind, x, y = g.layer.events.pop(0)
            if kind == "down" and not left and now - born > .6 and (hit := at(x, y)):  # a click that was meant for what was here before does not count
                left = now
                print(hit, flush=True)
        out = 0.0 if not left else 1.0 if g.still else min(1.0, (now - left) / .22)
        im, come = g.frame(now, born, out)
        g.layer.raw(im.tobytes(), X, Y - round((1 - come) * 26 * g.k), come)
        if out >= 1:
            return g.layer.close()
        time.sleep(.25 if g.still else max(.004, (.016 if now - born < 1.8 or left or g.over else .09) - (time.time() - now)))


def hole() -> None:
    import fx
    import veil
    from PIL import Image, ImageChops
    from porthole import E, LARGE, Hole
    q, p = rows(), fx.cursor()
    x1, y1, x2, y2 = veil.work_area(p.x, p.y)
    k = min(veil.scale(), (x2 - x1) / (LARGE[0] + 66), (y2 - y1) / (LARGE[1] + 66))
    h, pad, e = Hole(k, fx.calm()), 2 * (E + 9), round(E * k)
    layer = fx.Layer(round((LARGE[0] + pad) * k), round((LARGE[1] + pad) * k), (0, 0, 1, 1))  # one window for both sizes, or it would blink
    X, Y, born = x2 - layer.w, max(y1, y2 - layer.h - round(62 * k)), time.time()  # over the creature, which likes this corner
    last, goal, leave, shapes, size = born, 0.0, 0.0, {}, None
    while True:
        now = time.time()
        dt, last = min(.05, now - last), now
        while not q.empty():
            if (x := q.get()) is END:
                leave = leave or now + (0 if h.mood == "work" else 2.6)
            else:
                try:
                    h.hear(x, now)
                except (OSError, ValueError):
                    pass  # a picture that does not open
        while layer.events:
            if layer.events.pop(0)[0] == "down":
                goal = 1.0 - goal
        h.wide = goal if h.still or abs(goal - h.wide) < .004 else h.wide + (goal - h.wide) * min(1, dt * 11)
        im = h.frame(now, dt)
        w, t = im.width + 2 * e, im.height + 2 * e
        if im.size != size:  # only the porthole itself takes a click, not the empty place around it
            size = im.size
            layer.reach((layer.w - w + e, layer.h - t + e, *size))
        if size not in shapes:
            if len(shapes) > 4:
                shapes.clear()
            shapes[size] = shape(w, t, (e, e, e + im.width - 1, e + im.height - 1), 37 * k, 7 * k, .45)
        body, shade = shapes[size]
        page = Image.new("RGB", body.size)
        page.paste(im, (e, e))
        r, g, b = ImageChops.multiply(page, body).split()
        full = Image.new("RGBA", (layer.w, layer.h))
        full.paste(Image.merge("RGBA", (b, g, r, shade)), (layer.w - w, layer.h - t))
        come = 1.0 if h.still else fx.ease((now - born) / .45)
        out = 0.0 if not leave or now < leave else 1.0 if h.still else min(1.0, (now - leave) / .3)
        layer.raw(full.tobytes(), X, Y + round((1 - come + out) * 26 * k), come * (1 - out))
        if out >= 1:
            return layer.close()
        busy = now - h.came < .6 or now - h.hit < .6 or 0 < h.wide < 1 or now - born < 1 or now - h.changed < .5
        time.sleep(max(.004, (.25 if h.still else .033 if busy else .07) - (time.time() - now)))


def player() -> None:
    import fx
    import veil
    from PIL import Image, ImageChops
    from player import E, TOP, Player
    q = rows()
    o = q.get()
    if o is END:
        return
    c = fx.cursor()
    x1, y1, x2, y2 = veil.work_area(c.x, c.y)
    k = min(veil.scale(), (x2 - x1) / (780 + 2 * E), (y2 - y1) / (420 + 2 * E))
    p = Player(o, k, fx.calm(), ((x2 - x1) / k, (y2 - y1) / k))
    w, h = round((p.W + 2 * E) * k), round((p.H + 2 * E) * k)
    layer = fx.Layer(w, h, (E * k, E * k, p.W * k, p.H * k))
    body, shade = shape(w, h, tuple(v * k for v in (E, E, E + p.W, E + p.H)), 20 * k, 9 * k, .5)
    X, Y, born, left, held, grab = round((x1 + x2 - w) / 2), round((y1 + y2 - h) / 2), time.time(), 0.0, "", (0, 0)
    while True:
        now, c = time.time(), fx.cursor()
        mx, my = (c.x - X) / k - E, (c.y - Y) / k - E
        p.over = held or p.hit(mx, my)
        if not q.empty():
            left = left or now  # the program ended
        while layer.events:
            kind, x, y = layer.events.pop(0)
            if kind == "up":
                held = ""
            elif kind == "down" and now - born > .4:
                there, x, y = (x, y), x / k - E, y / k - E
                hit = p.hit(x, y)
                if hit == "close":
                    left = left or now
                elif hit == "save":
                    if p.saved:
                        subprocess.Popen(["open" if MAC else "xdg-open", p.saved], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                    elif not p.saving:
                        p.saving = True
                        threading.Thread(target=p.save).start()  # it ends its file also when the window closes meanwhile
                elif hit:
                    p.click(hit, x)
                    held = "time" if hit == "time" else ""
                elif y < TOP:
                    held, grab = "move", there
        if held == "time":
            p.click("time", mx)
        elif held == "move":
            X, Y = c.x - grab[0], c.y - grab[1]
        come = 1.0 if p.still else fx.ease((now - born) / .5)
        out = 0.0 if not left else 1.0 if p.still else min(1.0, (now - left) / .2)
        if out >= 1:
            return layer.close()
        im = Image.new("RGB", (w, h), p.DARK)
        im.paste(p.frame(now, born), (round(E * k), round(E * k)))
        r, g, b = ImageChops.multiply(im, body).split()
        layer.raw(Image.merge("RGBA", (b, g, r, shade)).tobytes(), X, Y + round((1 - come + out * .5) * 34 * k), come * (1 - out))
        busy = p.playing or held or now - born < 2 or now - p.changed < 1.5 or now - p.since < 1 or left or p.over
        time.sleep(max(.003, (.033 if busy and not p.still else .08) - (time.time() - now)))


def center() -> None:
    import fx
    import veil
    from center import E, TOP, W, Center, paint, pressed
    from PIL import Image
    q, p = rows(), fx.cursor()
    x1, y1, x2, y2 = veil.work_area(p.x, p.y)
    k = min(veil.scale(), (x2 - x1) / (W + 2 * E), (y2 - y1) / (560 + 2 * E))
    c, layer, masks, X, Y = Center(k, fx.calm()), None, None, None, 0
    born, left, held, grab = time.time(), 0.0, False, (0, 0)
    while True:
        now, p = time.time(), fx.cursor()
        while not q.empty():
            if (x := q.get()) is END:
                left = left or now
            else:
                c.hear(x)
        size = round((W + 2 * E) * k), round((c.H + 2 * E) * k)
        if layer is None or (layer.w, layer.h) != size:
            old, layer = layer, fx.Layer(*size, (E * k, E * k, W * k, c.H * k))
            X, Y = (round((x1 + x2 - layer.w) / 2) if X is None else X), max(y1, round((y1 + y2 - layer.h) / 2))
            masks = shape(layer.w, layer.h, tuple(v * k for v in (E, E, E + W, E + c.H)), 20 * k, 9 * k, .5)
            old and old.close()
        c.over = c.hit((p.x - X) / k - E, (p.y - Y) / k - E)
        while layer.events:
            kind, x, y = layer.events.pop(0)
            if kind == "up":
                held = False
            elif kind == "down" and now - born > .4 and not left:
                if hit := c.hit(x / k - E, y / k - E):
                    left = pressed(c, hit) and now or left
                elif y / k - E < TOP:
                    held, grab = True, (x, y)
        if held:
            X, Y = p.x - grab[0], p.y - grab[1]
        come = 1.0 if c.still else fx.ease((now - born) / .45)
        out = 0.0 if not left else 1.0 if c.still else min(1.0, (now - left) / .2)
        if out >= 1:
            return layer.close()
        paint(layer, c, masks, now, born, X, Y + round((1 - come + out * .5) * 34 * k), come * (1 - out), Image)
        lively = left or held or c.over or now - born < 1.5 or c.busy(now)
        time.sleep(max(.003, (.033 if lively and not c.still else .09) - (time.time() - now)))


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    waves.stand_in()
    {"arrow": arrow, "marks": marks, "gauge": gauge, "hole": hole, "player": player, "center": center}[sys.argv[1]]()
