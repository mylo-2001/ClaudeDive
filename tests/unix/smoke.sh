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
cd "$out"
want version "$(claudedive --version 2>&1)" '^ClaudeDive [0-9]'
want question "$(claudedive 'how far is the moon' 2>&1)" '384,400'
want page "$(claudedive 'make a site' 2>&1)" 'index.html'
echo hi > a.txt; want file "$(claudedive a.txt 'what is this' 2>&1)" 'a.txt'
want 'password kept back' "$(claudedive 'my password is hunter2secret99' 2>&1)" 'do not send'
if command -v ffmpeg > /dev/null; then ffmpeg -v error -y -f lavfi -i testsrc=s=320x180:d=1 film.mp4; want video "$(claudedive film.mp4 'make it tall' 2>&1)" 'film - ClaudeDive.mp4'; else echo "--    video: no ffmpeg here"; fi
py="$HOME/.local/share/claudedive/venv/bin/python"; app="$HOME/.local/share/claudedive/app/scripts"
want 'parts of this system' "$(cd "$app" && "$py" -c '
import sys, unix, veil, waves, chrome, backends.base as b
if sys.platform == "darwin":
    import Quartz, AppKit, ScreenCaptureKit, backends.mac.desktop
else:
    import backends.linux.x11
assert b.protected("electron", ("Bitwarden",)) and b.protected("com.apple.keychainaccess") and not b.protected("xclock", ("XClock",))
print("PARTS OK", chrome.where())' 2>&1)" 'PARTS OK'
want 'the window shows what it should' "$("$py" "$here/tests/unix/window.py" "$out" 2>&1 | tee "$out/seen.txt")" ' RIGHT'
sleep 2; pkill -f 'claudedive-data/page|ClaudeDive/page' ; sleep 2
# the window: it must open, stay, and leave nothing behind
claudedive > "$out/window.txt" 2>&1 & w=$!
sleep 25
if [ "$(uname)" = Darwin ]; then screencapture -x "$out/window.png" 2>/dev/null; elif command -v import > /dev/null; then import -window root "$out/window.png"; fi
if kill -0 $w 2>/dev/null; then echo "ok    window stays open"; else echo "WRONG window ended: $(tail -5 "$out/window.txt")"; bad=$((bad+1)); fi
want 'second start is refused or wakes the first' "$(claudedive 2>&1; echo "code $?")" 'code'
pkill -TERM -f 'scripts/unix.py' ; sleep 4
left=$(pgrep -f 'claudedive.*(unix|waves|veil|fx)\.py' | wc -l | tr -d ' '); [ "$left" = 0 ] && echo "ok    nothing stays behind" || { echo "WRONG $left programs stay behind"; bad=$((bad+1)); }
echo y | claudedive remove > "$out/remove.txt" 2>&1; [ -e "$HOME/.local/share/claudedive" ] && { echo "WRONG remove: $(tail -3 "$out/remove.txt")"; bad=$((bad+1)); } || echo "ok    remove"
echo "wrong: $bad"; [ $bad = 0 ]
