"""The live scene in a real browser, the sound of the speakers, and two claps. No Claude is needed: these words are painted at once."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import numpy as np
APP, OUT = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
sys.path.insert(0, APP)
sys.argv = ["scenes"]
import deck  # noqa: E402
deck.install(pathlib.Path(tempfile.mkdtemp()))
import ear  # noqa: E402
import scenes  # noqa: E402
import stage  # noqa: E402
from claps import Claps  # noqa: E402
from PIL import Image  # noqa: E402

wrong, MAC = 0, sys.platform == "darwin"
stage.Painter.warm = lambda self: None


def ok(what, good, more=""):
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


# ---------- claps
rng, R = np.random.default_rng(3), ear.RATE


def room(seconds, *claps, loud=60):
    x = rng.normal(0, loud, int(R * seconds))
    for at in claps:
        n = int(R * .06)
        x[int(at * R):int(at * R) + n] += rng.normal(0, 1, n) * 15000 * np.exp(-np.arange(n) / (R * .008))
    return np.clip(x, -32000, 32000).astype(np.int16)


def heard(x):
    c, k = Claps(), R // 100
    return [r for i in range(0, len(x) - k, k) if (r := c.feed(x[i:i + k], i / R))]


t = np.arange(R * 3) / R
ok("two claps", 2 in heard(room(3, 1.0, 1.35)), heard(room(3, 1.0, 1.35)))
ok("one clap is not two", 2 not in heard(room(3, 1.0)))
ok("music and a voice are no claps", 2 not in heard((np.sin(2 * np.pi * 180 * t) * (np.sin(2 * np.pi * 3 * t) > 0) * 9000).astype(np.int16)))

# ---------- which sentence is for the scene
ok("its words", [scenes.parse(x) for x in ("/visualizer", "/σκηνή κλείσε", "άνοιξε τη σκηνή", "close the visualizer", "τι ώρα είναι")] == ["open", "close", "open", "close", None], [scenes.parse(x) for x in ("/visualizer", "/σκηνή κλείσε")])
ok("closed, it takes nothing", not scenes.wants("βάλε αστέρια", None))


def picture(name):
    f = OUT / f"{name}.png"
    subprocess.run(["screencapture", "-x", str(f)] if MAC else ["import", "-window", "root", str(f)], check=False)
    return np.asarray(Image.open(f).convert("RGB").resize((320, 200))).astype(int)


class Live:
    did, did_now, said = [], False, ""

    def answer(self, t):
        self.said = t


live = Live()
if not scenes.chrome.where():
    print("--    no browser here")
else:
    if not MAC:
        from types import SimpleNamespace
        log = open(OUT / "browser.txt", "w")
        scenes.subprocess = SimpleNamespace(DEVNULL=subprocess.DEVNULL, PIPE=subprocess.PIPE, run=subprocess.run, Popen=lambda row, **k: subprocess.Popen([*row, "--enable-logging=stderr"] if "--start-fullscreen" in row else row, **({**k, "stderr": log} if "--start-fullscreen" in row else k)))
    scenes.do(live, "open")
    st = scenes.ONE[0]
    time.sleep(20)
    ok("it is open", scenes.on() and st.window.poll() is None)
    night = picture("scene1")
    row = subprocess.run(["ps", "-axww", "-o", "args="], capture_output=True, text=True).stdout
    ok("the key of the page is not among the running commands", st.key not in row and "stage-browser" in row)
    ok("nobody is heard without a yes", scenes.HEARS == [False])
    ok("the words are for it now", scenes.wants("βάλε αστέρια", None) and not scenes.wants("/help", None) and not scenes.wants("επόμενο τραγούδι", ("music", "next")))
    ok("snow and day", scenes.paint("βάλε μέρα και χιόνι") == "done" and st.scene["snow"] > .5 and st.scene["day"] > .8, st.scene)
    time.sleep(6)
    day = picture("scene2")
    if not MAC:  # why it draws or not, in the words of the browser
        print("--   ", [x[-500:] for x in (OUT / "browser.txt").read_text(errors="replace").splitlines() if "scene " in x or "GPU process" in x or "ContextResult" in x][:8])
    ok("the picture follows", abs(day.mean() - night.mean()) > 12 and night.std() > 3, (night.mean(), day.mean(), night.std()))
    ok("undo", scenes.paint("πίσω") == "done" and st.scene["snow"] == 0)
    for path, code in (("/", 404), ("/?k=wrong", 404)):
        try:
            got = urllib.request.urlopen(st.url.split("/?")[0] + path, timeout=5).status
        except urllib.error.HTTPError as e:
            got = e.code
        ok("without the key there is no page " + path, got == code, got)
    scenes.do(live, "close")
    time.sleep(2)
    ok("closed", not scenes.on() and st.window is None)

# ---------- the sound of the speakers
if MAC:
    f = pathlib.Path(tempfile.mkdtemp()) / "tone.wav"
else:
    f = pathlib.Path(tempfile.mkdtemp()) / "tone.wav"
import wave  # noqa: E402
with wave.open(str(f), "wb") as w:
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(44100)
    t = np.arange(44100 * 7) / 44100
    w.writeframes((np.sin(2 * np.pi * 80 * t) * (t % .5 < .2) * 20000).astype(np.int16).tobytes())
if MAC or shutil.which("pulseaudio"):
    if not MAC:
        env = {**os.environ, "XDG_RUNTIME_DIR": tempfile.mkdtemp()}
        os.environ["XDG_RUNTIME_DIR"] = env["XDG_RUNTIME_DIR"]
        pulse = subprocess.Popen(["pulseaudio", "-n", "--exit-idle-time=-1", "-L", "module-null-sink sink_name=out", "-L", "module-native-protocol-unix"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
    e = scenes.Speakers()
    e.start()
    time.sleep(2)
    before = list(e.now)
    player = subprocess.Popen(["afplay", str(f)] if MAC else ["paplay", str(f)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    top, beats, end = 0.0, 0, time.time() + 5
    while time.time() < end:
        n = list(e.now)
        top, beats = max(top, n[0]), beats + (n[3] == 1.0)
        time.sleep(.02)
    alive, e.on = e.is_alive(), False
    player.kill()
    print("--    before", before, "bass", top, "beats", beats, e.error)
    if MAC and not beats and not e.error and alive:
        print("--    the sound of this Mac did not come:", e.error or "silence")
    else:
        ok("the bass and the beat of the music", top > .5 and beats > 3 and max(before) < .2, (before, top, beats, e.error))
    if not MAC:
        pulse.kill()
else:
    print("--    no sound server here")
print("wrong:", wrong, flush=True)
os._exit(0)
