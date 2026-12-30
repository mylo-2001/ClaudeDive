"""Linux and Mac: the live scene of stage.py. Here is only what differs from Windows: the window, the sound of the speakers, and which sentences are for the scene.
The sound is measured in memory and never kept. Claude gets the words that are for the scene, nothing else."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import threading
import time

import numpy as np

import chrome
import lang
import screen as s
import stage
from rules import Stop, plain

say, MAC, RATE = lang.say, sys.platform == "darwin", 44100
FLAGS = ("--start-fullscreen", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-background-networking", "--disable-component-update", "--hide-crash-restore-bubble",
         "--autoplay-policy=user-gesture-required", "--password-store=basic", "--use-mock-keychain")
# what still goes to ClaudeDive itself while the scene is open; everything else is painted
BESIDE = {"scene", "music", "computer", "tv", "home", "doctor", "help", "mode", "pause", "resume", "language", "look", "update", "shot", "memory", "vault", "game", "marked", "tour"}
ONE: list[stage.Stage] = []  # at most one scene
HEARS = [False]  # may everything the open microphone hears go to it? Asked each time it opens


def on() -> bool:
    return bool(ONE) and ONE[0].on


def browse(url: str, here: bool) -> subprocess.Popen:
    exe = chrome.where()
    if not exe:
        raise Stop(say("Χρειάζομαι Chrome, Edge, Chromium ή Brave. Από το Snap δεν γίνεται.", "I need Chrome, Edge, Chromium or Brave. One from Snap does not work."))
    try:
        import veil
        some = veil.areas()
    except Exception:  # noqa: BLE001 - no screen can be asked: the browser finds a place itself
        some = [(0, 0, 0, 0)]
    first = s.STATE / "scene.html"  # the address holds a key, and what a program is started with can be read by others on this computer
    first.unlink(missing_ok=True)
    with open(first, "w", encoding="utf-8", opener=lambda p, f: os.open(p, f | os.O_EXCL, 0o600)) as f:
        f.write(f'<!doctype html><meta http-equiv="refresh" content="0;url={url}"><body style="background:#000">')
    x, y = some[0 if here or len(some) < 2 else 1][:2]
    # the last two: it draws without a graphics card too, and a slow one may take its time for the first picture; it is safe here because this browser has a folder of its own and shows only our page
    return s.tie(subprocess.Popen([exe, f"--user-data-dir={s.STATE / 'stage-browser'}", f"--app={first.as_uri()}", f"--window-position={round(x) + 40},{round(y) + 40}", "--window-size=1200,700", *FLAGS,
                                   "--enable-unsafe-swiftshader", "--disable-gpu-watchdog"],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=chrome.clean()))


def tap() -> list[str]:
    """Linux: the program that gives what the speakers play. Never the microphone."""
    if at := shutil.which("parec"):
        return [at, "-d", "@DEFAULT_MONITOR@", "--format=float32le", f"--rate={RATE}", "--channels=1", "--latency-msec=25", "--client-name=ClaudeDive"]
    if at := shutil.which("pw-record"):
        return [at, "-P", "{ stream.capture.sink=true }", "--raw", "--format", "f32", "--rate", str(RATE), "--channels", "1", "-"]
    if at := shutil.which("ffmpeg"):
        return [at, "-v", "error", "-f", "pulse", "-i", "@DEFAULT_MONITOR@", "-ar", str(RATE), "-ac", "1", "-f", "f32le", "-"]
    raise OSError("no program gives the sound of the speakers")


class Speakers(stage.Ear):
    """Only four numbers leave this class."""

    def listen(self) -> None:
        self.mac() if MAC else self.linux()

    def linux(self) -> None:
        p, meter = s.tie(subprocess.Popen(tap(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)), stage.Meter(RATE)

        def read() -> None:
            while b := p.stdout.read(RATE // 40 * 4):
                x = np.frombuffer(b[:len(b) // 4 * 4], np.float32)
                self.raw(x, RATE)
                meter.add(x)
        t = threading.Thread(target=read, daemon=True)
        t.start()
        try:
            while self.on and t.is_alive():
                self.now = meter.numbers()
                time.sleep(.025)
        finally:
            p.poll() is None and p.kill()
            p.wait()

    def mac(self) -> None:
        """Through the same permission of the Mac as looking at a window; without it the scene moves with the voice only."""
        import CoreMedia
        import Quartz
        import ScreenCaptureKit as sc
        from backends.mac import desktop
        if not Quartz.CGPreflightScreenCaptureAccess():
            raise OSError("no permission")
        got = desktop._await(lambda cb: sc.SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(False, True, cb))
        meter = stage.Meter(48000)
        c = sc.SCStreamConfiguration.alloc().init()
        c.setCapturesAudio_(True)
        c.setSampleRate_(48000)
        c.setChannelCount_(1)
        c.setWidth_(2)  # the picture is not wanted
        c.setHeight_(2)
        c.setMinimumFrameInterval_(CoreMedia.CMTimeMake(1, 1))
        out = tap_of_mac().alloc().init()

        def take(x) -> None:
            self.raw(x, 48000)
            meter.add(x)
        out.take = take
        flow = sc.SCStream.alloc().initWithFilter_configuration_delegate_(sc.SCContentFilter.alloc().initWithDisplay_excludingWindows_(got.displays()[0], []), c, None)
        ok, why = flow.addStreamOutput_type_sampleHandlerQueue_error_(out, sc.SCStreamOutputTypeAudio, None, None)
        if not ok:
            raise OSError(str(why)[:80])
        flow.startCaptureWithCompletionHandler_(lambda e: setattr(self, "error", str(e)[:80]) if e else None)
        try:
            while self.on and not self.error:
                self.now = meter.numbers()
                time.sleep(.025)
        finally:
            flow.stopCaptureWithCompletionHandler_(lambda e: None)
        if self.error:
            raise OSError(self.error)


def others(stop: threading.Event):
    """Mac: what the speakers play as pieces of 30 ms like those of the microphone, for the notes of a call."""
    import queue

    import ear
    q: queue.Queue = queue.Queue()

    class Whole(Speakers):
        def raw(self, x, rate: int) -> None:
            n = len(x) // 3 * 3
            q.put((np.clip(x[:n].reshape(-1, 3).mean(1), -1, 1) * 32767).astype(np.int16).tobytes())  # 48000 to 16000 a second
    e, have, size = Whole(), b"", ear.RATE * 30 // 1000 * 2
    e.start()
    try:
        while not stop.is_set():
            try:
                have += q.get(timeout=1)
            except queue.Empty:
                if e.error:
                    raise ear.Trouble("closed") from None
                continue
            while len(have) >= size:
                yield have[:size]
                have = have[size:]
    finally:
        e.on = False


def tap_of_mac():
    """The class that takes the sound; the Mac knows each name only once."""
    if TAP:
        return TAP[0]
    import CoreMedia
    import objc
    from Foundation import NSObject

    class ClaudeDiveSound(NSObject, protocols=[objc.protocolNamed("SCStreamOutput")]):
        def stream_didOutputSampleBuffer_ofType_(self, stream, buf, kind):  # noqa: N802 - the name of the Mac
            if kind == 1 and (b := CoreMedia.CMSampleBufferGetDataBuffer(buf)):
                n = CoreMedia.CMBlockBufferGetDataLength(b)
                bad, data = CoreMedia.CMBlockBufferCopyDataBytes(b, 0, n, None)
                if not bad:
                    self.take(np.frombuffer(bytes(data)[:n // 4 * 4], np.float32))
    TAP.append(ClaudeDiveSound)
    return TAP[0]


TAP: list = []


def parse(text: str) -> str | None:
    """'open', 'open here' or 'close'."""
    if m := re.fullmatch(r"/(?:visualizer|scene|σκηνη)\b\s*(.*)", plain(text).strip()):
        return "close" if re.match(r"(?:close|off|stop|κλεισ|σταματ)", m[1]) else "open here" if re.match(r"(?:here|εδω|main)", m[1]) else "open"
    return stage.parse(plain(text))


def wants(text: str, got) -> bool:
    """While it is open: is this sentence for the scene? got: what it would be otherwise."""
    if not on() or text.lstrip().startswith("/"):
        return False
    t = plain(text)
    if got and got[0] == "music" and got[1].startswith("song|") and re.search(r"ουραν|αστερ|φωτ", t):
        return True
    return not got or got[0] not in BESIDE or bool(stage.quick(t))


def do(live, what: str, host=None) -> None:
    if what == "close":
        if not on():
            return live.answer(say("Δεν είναι ανοιχτή", "It is not open"))
        ONE[0].close()
        return live.answer(say("Έκλεισα τη σκηνή", "The visualizer is closed"))
    if not ONE:
        ONE.append(stage.Stage())
    HEARS[0] = False
    ONE[0].open("here" in what)
    if host and host.right("always") and host.right("mic"):
        HEARS[0] = host.sure(say("Το μικρόφωνο είναι ανοιχτό. Όσο είναι ανοιχτή η σκηνή, να στέλνω στο Claude τα λόγια όλων όσων ακούω, για να τα ζωγραφίζω; Με «όχι» ζωγραφίζω μόνο ό,τι μου λες με το όνομά μου.",
                                 "The microphone is open. While the scene is open, shall I send the words of everyone I hear to Claude, to paint them? With “no” I paint only what you say to me by name."))
    live.did, live.did_now = [(say("σκηνή", "visualizer"), lambda: (ONE[0].close(), True)[1])], True
    return live.answer(say("Γράψε, πες ή τραγούδα τι να ζωγραφίσω", "Write, say or sing what to paint"))


def paint(text: str) -> str:
    """What became of the words: 'done', 'skip', 'late', or 'pass' when they are for ClaudeDive itself."""
    if re.fullmatch(r"(?:γυρνα (?:το )?πισω|πισω|οπωσ (?:ηταν|πριν)|αναιρεση|undo)\W*", plain(text)):
        return "done" if ONE[0].undo() else "skip"
    return ONE[0].say(text)


def close() -> None:
    on() and ONE[0].close()
