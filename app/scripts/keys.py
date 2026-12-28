"""Keys for models of the person's own. The window that takes one is a process of its own and writes it straight to the Credential Manager of Windows; the rest of ClaudeDive only
learns that it is there. The person finds it under Windows Credentials as "ClaudeDive: <address>" and can delete it there."""
from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path

import lang
import screen as s

say = lang.say
GOOD = re.compile(r"[\x21-\x7e]{8,500}")


def name(host: str) -> str:
    if not re.fullmatch(r"[a-z0-9.\[\]:-]{1,200}", host):
        raise ValueError("no address")
    return f"ClaudeDive: {host}"


def read(host: str) -> str:
    import pywintypes
    import win32cred
    try:
        blob = win32cred.CredRead(name(host), win32cred.CRED_TYPE_GENERIC)["CredentialBlob"]
        got = blob.decode("utf-16-le") if isinstance(blob, bytes) else str(blob)
    except (pywintypes.error, UnicodeDecodeError, ValueError):
        return ""
    return got if GOOD.fullmatch(got) else ""


def write(host: str, key: str) -> None:
    import win32cred
    if not GOOD.fullmatch(key):
        raise ValueError("not a key")
    win32cred.CredWrite({"Type": win32cred.CRED_TYPE_GENERIC, "TargetName": name(host), "UserName": "ClaudeDive", "CredentialBlob": key, "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE}, 0)


def forget(host: str) -> None:
    import pywintypes
    import win32cred
    try:
        win32cred.CredDelete(name(host), win32cred.CRED_TYPE_GENERIC)
    except pywintypes.error:
        pass


def window(host: str, going) -> bool:
    """Waits for the person. The key itself never comes back here."""
    name(host)
    p = s.tie(subprocess.Popen([sys.executable, str(Path(__file__).resolve()), host], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=0x08000000))
    end = time.time() + 300
    while p.poll() is None:
        if time.time() > end or not going():
            p.kill()
            return False
        time.sleep(.1)
    return p.stdout.read().strip() == "saved"


def main(host: str) -> None:
    import sheet
    done = []

    def press(_: str) -> bool:
        try:
            write(host, box.entry.get().strip())
        except Exception:  # noqa: BLE001 - the words of an error could hold the key
            box.wrong(say("Αυτό δεν μοιάζει με κλειδί. Επικόλλησέ το ολόκληρο.", "This does not look like a key. Paste all of it."))
            return False
        done.append(1)
        return True
    box = sheet.Sheet(say(f"Κλειδί για το {host}", f"Key for {host}"),
                      say("Φυλάγεται στη Διαχείριση διαπιστευτηρίων των Windows σου και πηγαίνει μόνο σε αυτή τη διεύθυνση. Το Claude δεν το βλέπει.",
                          "It is kept in the Credential Manager of your Windows and goes only to this address. Claude does not see it."),
                      [("no", say("Άκυρο", "Cancel")), ("yes", say("Φύλαξέ το", "Keep it"))], press, secret=True)
    box.root.mainloop()
    print("saved" if done else "no", flush=True)


if __name__ == "__main__" and len(sys.argv) == 2:
    main(sys.argv[1])
