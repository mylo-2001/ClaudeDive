"""Wayland: a picture that the person takes for us. The window of their own desktop asks which one it may be; ClaudeDive sees only that one."""
from __future__ import annotations

import os
import secrets
import stat
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

import lang

say = lang.say
AT, NAME = "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Desktop"


class Trouble(Exception):
    pass


def picture(wait: float = 120, ask: bool = True, going=lambda: True):
    """The chosen picture (Pillow). Trouble: a no, too late, or a desktop without this service."""
    from jeepney import DBusAddress, HeaderFields, MatchRule, MessageType, message_bus, new_method_call
    from jeepney.io.blocking import open_dbus_connection
    from PIL import Image
    none = say("Αυτό το Linux δεν έχει παράθυρο για φωτογραφίες (xdg-desktop-portal).", "This Linux has no window for pictures (xdg-desktop-portal).")
    try:
        bus = open_dbus_connection("SESSION")
    except (KeyError, OSError):
        raise Trouble(none) from None
    try:
        token = "claudedive" + secrets.token_hex(6)
        path = f"{AT}/request/{bus.unique_name[1:].replace('.', '_')}/{token}"
        rule = MatchRule(type="signal", interface="org.freedesktop.portal.Request", member="Response", path=path)
        bus.send_and_get_reply(message_bus.AddMatch(rule), timeout=5)
        begun = time.time()
        r = bus.send_and_get_reply(new_method_call(DBusAddress(AT, NAME, "org.freedesktop.portal.Screenshot"), "Screenshot", "sa{sv}",
                                                   ("", {"handle_token": ("s", token), "interactive": ("b", ask), "modal": ("b", True)})), timeout=25)
        if r.header.message_type != MessageType.method_return:
            why = str(r.header.fields.get(HeaderFields.error_name, "")).rsplit(".", 1)[-1][:40]
            raise Trouble(f"{none} {why}".strip())
        desk = r.header.fields.get(HeaderFields.sender)
        while going() and time.time() - begun < wait:
            try:
                m = bus.receive(timeout=.5)
            except TimeoutError:
                continue
            f = m.header.fields
            if m.header.message_type != MessageType.signal or f.get(HeaderFields.path) != path or f.get(HeaderFields.member) != "Response" or not desk or f.get(HeaderFields.sender) != desk:
                continue
            code, got = m.body
            uri = urlparse(str(got.get("uri", ("s", ""))[1]))
            if code or uri.scheme != "file" or uri.netloc not in ("", "localhost"):
                raise Trouble(say("Εντάξει, δεν πήρα φωτογραφία.", "All right, I took no picture."))
            file = Path(unquote(uri.path))
            try:
                with Image.open(file) as im:
                    return im.convert("RGB")
            except (Image.DecompressionBombError, ValueError, SyntaxError) as e:
                raise Trouble(say("Δεν μπόρεσα να διαβάσω τη φωτογραφία.", "I could not read the picture.")) from e
            finally:
                try:
                    made = file.lstat()
                    if stat.S_ISREG(made.st_mode) and made.st_uid == os.getuid() and made.st_mtime >= begun - 2:
                        file.unlink()  # it was made for this question only
                except OSError:
                    pass
        raise Trouble(say("Δεν διάλεξες παράθυρο.", "You chose no window."))
    except (OSError, TimeoutError) as e:
        raise Trouble(none if not isinstance(e, TimeoutError) else say("Δεν απάντησε το παράθυρο του Linux.", "The window of your Linux did not answer.")) from None
    finally:
        bus.close()
