"""A pretend music program on the desktop bus, for the test: /usr/bin/python3 mpris.py FILE. It writes down what it was told."""
import sys

from gi.repository import Gio, GLib

SONGS, at, state, did = [("First", "A"), ("Second", "B"), ("Third", "C")], [0], ["Playing"], open(sys.argv[1], "w", buffering=1)
XML = """<node><interface name="org.mpris.MediaPlayer2.Player"><method name="Next"/><method name="Previous"/><method name="Pause"/><method name="Play"/>
<property name="PlaybackStatus" type="s" access="read"/><property name="Metadata" type="a{sv}" access="read"/></interface></node>"""


def call(bus, sender, path, face, name, args, back):
    did.write(name + "\n")
    at[0] = (at[0] + {"Next": 1, "Previous": -1}.get(name, 0)) % len(SONGS)
    state[0] = {"Pause": "Paused", "Play": "Playing"}.get(name, state[0])
    back.return_value(None)


def read(bus, sender, path, face, name):
    if name == "PlaybackStatus":
        return GLib.Variant("s", state[0])
    return GLib.Variant("a{sv}", {"xesam:title": GLib.Variant("s", SONGS[at[0]][0]), "xesam:artist": GLib.Variant("as", [SONGS[at[0]][1]])})


Gio.bus_own_name(Gio.BusType.SESSION, "org.mpris.MediaPlayer2.pretend", 0, lambda bus, n: bus.register_object("/org/mpris/MediaPlayer2", Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], call, read, None), None, None)
GLib.MainLoop().run()
