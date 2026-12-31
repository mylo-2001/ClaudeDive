#!/bin/sh
# sh wayland.sh sway|gnome OUT: starts that desktop without a screen and tries ClaudeDive in it. Run it inside dbus-run-session, on a computer for tests.
kind=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); here=$(cd "$(dirname "$0")/../.." && pwd); app="$here/app/scripts"
box=$(mktemp -d); export XDG_RUNTIME_DIR="$box/run" XDG_SESSION_TYPE=wayland LIBGL_ALWAYS_SOFTWARE=1 NO_AT_BRIDGE=0 GTK_MODULES=gail:atk-bridge CLAUDEDIVE_LANG=en
mkdir -m 700 "$XDG_RUNTIME_DIR"; unset DISPLAY WAYLAND_DISPLAY
if [ "$kind" = sway ]; then
  printf 'xwayland force\noutput HEADLESS-1 resolution 1280x800\n' > "$box/sway.conf"
  WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 sway -c "$box/sway.conf" > "$out/desktop.txt" 2>&1 & desk=$!
else
  gnome-shell --headless --wayland --virtual-monitor 1280x800 > "$out/desktop.txt" 2>&1 & desk=$!
fi
for _ in $(seq 40); do WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1); [ -n "$WAYLAND_DISPLAY" ] && break; sleep 1; done
sleep 6; export WAYLAND_DISPLAY
x=$(ls /tmp/.X11-unix 2>/dev/null | tail -1 | tr -d X); [ -n "$x" ] && export DISPLAY=":$x"
key=$(ls "$XDG_RUNTIME_DIR"/.mutter-Xwaylandauth* 2>/dev/null | head -1); [ -n "$key" ] && export XAUTHORITY="$key"  # a real session has it already
if [ "$kind" = sway ]; then  # the real window for pictures, with a stand-in for the person who marks a part
  mkdir "$box/person"; printf '#!/bin/sh\n[ -e "%s/no" ] && exit 1\necho "10,20 300x200"\n' "$box" > "$box/person/slurp"; chmod +x "$box/person/slurp"
  export PATH="$box/person:$PATH" XDG_CURRENT_DESKTOP=sway CHOSEN=300x200 NO="$box/no"
  pipewire > /dev/null 2>&1 & sound=$!  # the window for pictures does not start without it
  dbus-update-activation-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP PATH XDG_RUNTIME_DIR
fi
python "$here/tests/unix/wayland.py" "$app" "$out"
python "$here/tests/unix/liar.py" "$app"
GDK_BACKEND=wayland /usr/bin/python3 "$here/tests/unix/form.py" "$out/pressed.json" 2>/dev/null & form=$!
sleep 5
python "$here/tests/unix/hands.py" "$out/pressed.json" "$app" "$form"
kill "$form" "$desk" $sound
