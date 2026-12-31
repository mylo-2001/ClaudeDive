#!/bin/sh
# Installs ClaudeDive on a throwaway Linux or Mac and uses it, with a stand-in for Claude. For a test machine only: it writes in the home folder.
# sh tests/unix/smoke.sh FOLDER-FOR-PICTURES
set -u
out=${1:-/tmp/claudedive-test}; mkdir -p "$out" "$HOME/bin"; bad=0
here=$(cd "$(dirname "$0")/../.." && pwd); cp "$here/tests/unix/claude" "$HOME/bin/claude"; chmod +x "$HOME/bin/claude"
export PATH="$HOME/bin:$HOME/.local/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 CLAUDEDIVE_LANG=en
want(){ if printf '%s' "$2" | grep -q -- "$3"; then echo "ok    $1"; else echo "WRONG $1: $(printf '%s' "$2" | tail -5)"; bad=$((bad+1)); fi; }
cd "$here"
echo n | sh install.sh > "$out/refuse.txt" 2>&1; [ -e "$HOME/.local/bin/claudedive" ] && { echo "WRONG installed after a no"; bad=$((bad+1)); } || echo "ok    a no installs nothing"
echo y | sh install.sh > "$out/install.txt" 2>&1; want install "$(cat "$out/install.txt")" 'Done. Open it'
want 'the wrong system is refused' "$(sh install.sh -windows 2>&1)" 'This computer runs'
if [ "$(uname)" = Darwin ]; then mine=-mac; other=linux; else mine=-linux; other=mac; fi
want 'the right system may be named' "$(sh install.sh $mine check 2>&1)" 'Installed: /'
left=$(cd "$HOME/.local/share/claudedive/app" && ls -d scripts/voice.py scripts/panel.py scripts/backends/$other 2>/dev/null); want 'only the files of this system' "none:$left" '^none:$'
want 'an update that breaks brings the old version back' "$(rm -rf /tmp/cdbad; cp -r . /tmp/cdbad; rm /tmp/cdbad/app/scripts/menu.py; sh /tmp/cdbad/install.sh --yes 2>&1; ls "$HOME/.local/share/claudedive/app/scripts/menu.py")" 'not complete'
want 'and it still runs' "$(claudedive --version 2>&1)" '^ClaudeDive [0-9]'
cd "$out"
want version "$(claudedive --version 2>&1)" '^ClaudeDive [0-9]'
want question "$(claudedive 'how far is the moon' 2>&1)" '384,400'
want page "$(claudedive 'make a site' 2>&1)" 'index.html'
echo hi > a.txt; want file "$(claudedive a.txt 'what is this' 2>&1)" 'a.txt'
want 'password kept back' "$(claudedive 'my password is hunter2secret99' 2>&1)" 'do not send'
if command -v ffmpeg > /dev/null; then ffmpeg -v error -y -f lavfi -i testsrc=s=320x180:d=1 film.mp4; want video "$(claudedive film.mp4 'make it tall' 2>&1)" 'film - ClaudeDive.mp4'; else echo "--    video: no ffmpeg here"; fi
for p in python python3 /usr/bin/python3; do $p -c "import tkinter" 2> /dev/null && { CD_TK=$(command -v $p); export CD_TK; break; }; done  # the pretend programs of the tests are windows of tkinter, which ClaudeDive itself does not need
py="$HOME/.local/share/claudedive/venv/bin/python"; app="$HOME/.local/share/claudedive/app/scripts"
want 'parts of this system' "$(cd "$app" && "$py" -c '
import sys, unix, veil, waves, chrome, backends.base as b
if sys.platform == "darwin":
    import Quartz, AppKit, ScreenCaptureKit, backends.mac.desktop
else:
    import backends.linux.x11
assert b.protected("electron", ("Bitwarden",)) and b.protected("com.apple.keychainaccess") and not b.protected("xclock", ("XClock",))
print("PARTS OK", chrome.where())' 2>&1)" 'PARTS OK'
# First what presses with the real mouse: a new Mac asks about the local network when another part looks for devices, and that question stays in front of everything.
bus=""; [ "$(uname)" = Linux ] && command -v dbus-run-session > /dev/null && bus="dbus-run-session --"
want 'the real mouse and keyboard in a strange program' "$("$py" "$here/tests/unix/finger.py" "$app" "$out" 2>&1 | tee "$out/finger.txt")" 'wrong: 0'
want 'whole jobs from program to program, by the picture' "$($bus "$py" "$here/tests/unix/anyapp.py" "$app" "$out" 2>&1 | tee "$out/anyapp.txt")" 'wrong: 0'
want 'the key that is held to speak' "$("$py" "$here/tests/unix/talkkey.py" "$app" 2>&1 | tee "$out/talkkey.txt")" 'wrong: 0'
want 'it plays a game' "$("$py" "$here/tests/unix/gamer.py" "$app" "$out" 2>&1 | tee "$out/gamer.txt")" 'wrong: 0'
want 'the window shows what it should' "$("$py" "$here/tests/unix/window.py" "$out" 2>&1 | tee "$out/seen.txt")" '[0-9] RIGHT'
want 'each step is read back' "$("$py" "$here/tests/common/proof.py" "$app" 2>&1 | tee "$out/proof.txt")" 'wrong: 0'
want 'the live stream' "$("$py" "$here/tests/common/stream.py" "$app" 2>&1 | tee "$out/stream.txt")" 'wrong: 0'
want 'words while speaking and live watching' "$("$py" "$here/tests/unix/parts.py" "$app" 2>&1 | tee "$out/parts.txt")" 'wrong: 0'
want 'the window in front' "$("$py" "$here/tests/unix/front.py" "$app" 2>&1 | tee "$out/front.txt")" 'wrong: 0'
want 'the checks before a release' "$("$py" "$here/tests/release/all.py" "$app" 2>&1 | tee "$out/release.txt")" 'wrong: 0'
want 'the commands of Windows' "$("$py" "$here/tests/unix/deck.py" "$app" 2>&1 | tee "$out/deck.txt")" 'wrong: 0'
want 'a server of their own, and news of Claude' "$("$py" "$here/tests/unix/far.py" "$app" 2>&1 | tee "$out/far.txt")" 'wrong: 0'
want 'the creature on the desktop' "$("$py" "$here/tests/unix/creature.py" "$out" "$app" 2>&1 | tee "$out/creature.txt")" 'wrong: 0'
want 'what it shows on the screen' "$("$py" "$here/tests/unix/shown.py" "$out" "$app" 2>&1 | tee "$out/shown.txt")" 'wrong: 0'
want 'folders, programs, tour, undo, update' "$("$py" "$here/tests/unix/around.py" "$app" 2>&1 | tee "$out/nearby.txt")" 'wrong: 0'
want 'Claude Code in a terminal, connections, table, remote' "$("$py" "$here/tests/unix/works.py" "$app" 2>&1 | tee "$out/works.txt")" 'wrong: 0'
want 'music, pictures of the screen, marked words, memory, dropped files' "$("$py" "$here/tests/unix/gear.py" "$app" "$out" 2>&1 | tee "$out/gear.txt")" 'wrong: 0'
if [ -n "$CD_OFFICE" ]; then want 'tables, slides and texts in LibreOffice' "$("$py" "$here/tests/unix/suite.py" "$app" "$out" 2>&1 | tee "$out/suite.txt")" 'wrong: 0'; else echo '--    no LibreOffice here'; fi
want 'the live scene and the claps' "$("$py" "$here/tests/unix/scenes.py" "$app" "$out" 2>&1 | tee "$out/scenes.txt")" 'wrong: 0'
want 'modes, memory, away, greetings, themes' "$("$py" "$here/tests/unix/guard.py" "$app" 2>&1 | tee "$out/guard.txt")" 'wrong: 0'
want 'listening all the time' "$("$py" "$here/tests/unix/always.py" "$app" 2>&1 | tee "$out/always.txt")" 'wrong: 0'
if [ -n "${CD_VOICE:-}" ]; then  # 190 MB, on an Intel Mac 480, so only where it is asked for
    if [ "$(uname)" = Darwin ]; then say -o "$out/said.wav" --data-format=LEI16@16000 'Make a small website for my bakery.'; more=""; for n in 1 2 3; do case $n in 1) w="I will call you tomorrow about the car.";; 2) w="Claude, open the calculator please.";; 3) w="The weather is nice today.";; esac; say -o "$out/more$n.wav" --data-format=LEI16@16000 "$w"; more="$more $out/more$n.wav"; done; else more=""; cp "$CD_VOICE" "$out/said.wav"; fi
    want 'a sentence is read' "$(cd "$app" && "$py" -c '
import ear, pathlib, sys, tempfile, wave
m = pathlib.Path(tempfile.mkdtemp()) / "speech" / "small.bin"
m.parent.mkdir(); ear.fetch(m)
if ear.MAC: import sounddevice; print("microphones", len([d for d in sounddevice.query_devices() if d["max_input_channels"]]))
w = wave.open(sys.argv[1]); print(ear.words(w.readframes(w.getnframes()), m, "en"))
if len(sys.argv) > 2:  # three sentences through an open microphone; one of them is for Claude
    import threading, time
    b = b"".join(bytes(48000) + (lambda w: w.readframes(w.getnframes()))(wave.open(x)) for x in sys.argv[2:]) + bytes(80000)
    r = ear.Reader(m, "en")
    for pcm in ear.ever(threading.Event(), (b[i:i + 960] for i in range(0, len(b), 960))):
        t = time.time(); s = r.ask(pcm); print("HEARD", repr(s), "| for Claude:", repr(ear.named(s)), round(time.time() - t, 1), "s")
    r.close()' "$out/said.wav" $more 2>&1 | tee "$out/voice.txt")" 'akery'
    [ -z "$more" ] || want 'only what is said to Claude counts' "$(grep -c 'for Claude: None' "$out/voice.txt") $(grep -ci "for Claude: 'open the calculator" "$out/voice.txt")" '^2 1$'
fi
if [ "$(uname)" = Darwin ]; then  # a Mac allows this only after a yes in its settings; where the test computer has none, that is what is written
    echo 'A first line.' > "$out/note.txt"; open -a TextEdit "$out/note.txt"; sleep 5
    (cd "$app" && "$py" -c '
import subprocess, hands
try:
    from backends.mac.desktop import desktop as d
    pid = int(subprocess.run(["pgrep", "-x", "TextEdit"], capture_output=True, text=True).stdout.split()[0])
    h = next(h for h in d.windows() if d.pid_of(h) == pid)
    r = hands.Mac(pid, d.title(h), tuple(d.rect(h)), lambda t: False); print("title", r.title())
    rows = r.rows(); print(hands.listed(rows)[:3000])
    f = next(x for x in rows if x["kind"] == "field")
    print("wrote", r.write(f, "Γεια from the hands. ", False), repr(r.attr(f["el"], "AXValue")))
except hands.Stop as e: print("STOP", e)') > "$out/hands.txt" 2>&1
    echo "--    hands on the Mac: $(tail -1 "$out/hands.txt")"; screencapture -x "$out/hands.png"; pkill -x TextEdit
elif /usr/bin/python3 -c 'import gi; gi.require_version("Gtk", "3.0")' 2>/dev/null && command -v dbus-run-session > /dev/null; then
    want 'the hands in a program' "$(NO_AT_BRIDGE=0 dbus-run-session -- sh -c '/usr/bin/python3 "$1/form.py" "$2/did.json" & f=$!; sleep 4; "$3" "$1/hands.py" "$2/did.json" "$4" $f; kill $f' x "$here/tests/unix" "$out" "$py" "$app" 2>&1 | tee "$out/hands.txt")" 'wrong: 0'
fi
sleep 2; pkill -f 'claudedive-data/page|ClaudeDive/page' ; sleep 2
# the program: the creature comes without the window, only /window brings the large one, and nothing stays behind
look() { if [ "$(uname)" = Darwin ]; then screencapture -x "$out/$1.png" 2>/dev/null; elif command -v import > /dev/null; then import -window root "$out/$1.png"; fi; }
pages() { pgrep -f 'claudedive-data/page|ClaudeDive/page' | wc -l | tr -d ' '; }
claudedive > "$out/window.txt" 2>&1 & w=$!
sleep 12; look start
want 'it starts with the creature alone' "mate $(pgrep -f 'mate\.py' | wc -l | tr -d ' ') pages $(pages)" '^mate [1-9][0-9]* pages 0$'
want 'a second start stays small' "$(claudedive 2>&1; echo "code $?")" 'code 0'
sleep 6; look field; want 'and opens no large window' "pages $(pages)" '^pages 0$'
want 'the window comes when it is asked for' "$(claudedive window 2>&1; echo "code $?")" 'code 0'
i=0; while [ "$(pages)" = 0 ] && [ $i -lt 30 ]; do sleep 1; i=$((i+1)); done; sleep 8; look window
if kill -0 $w 2>/dev/null && [ "$(pages)" != 0 ]; then echo "ok    window stays open"; else echo "WRONG window ended: $(tail -5 "$out/window.txt")"; bad=$((bad+1)); fi
pkill -TERM -f 'scripts/unix.py' ; sleep 4
left=$(pgrep -f 'claudedive.*(unix|waves|veil|fx|mate|shows|dive)\.py' | wc -l | tr -d ' '); [ "$left" = 0 ] && echo "ok    nothing stays behind" || { echo "WRONG $left programs stay behind"; bad=$((bad+1)); }
echo y | claudedive remove > "$out/remove.txt" 2>&1; [ -e "$HOME/.local/share/claudedive" ] && { echo "WRONG remove: $(tail -3 "$out/remove.txt")"; bad=$((bad+1)); } || echo "ok    remove"
echo "wrong: $bad"; [ $bad = 0 ]
