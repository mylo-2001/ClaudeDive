"""The hands in a real program (form.py), without Claude: what is written and pressed, and above all what is not."""
import json
import pathlib
import re
import sys

sys.path.insert(0, sys.argv[2])
import hands  # noqa: E402

file, pid, wrong, asked = pathlib.Path(sys.argv[1]), int(sys.argv[3]), 0, []
reach = (hands.Mac if hands.MAC else hands.Linux)(pid, "Customer card", (), lambda t: "Password" in t)
now = lambda: json.loads(file.read_text())


def ok(what, good):
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else now(), flush=True)


def do(kind, name, yes=False, at="button", **more):
    rows = reach.rows()
    n = next((i for i, r in enumerate(rows, 1) if r["kind"] == ("field" if kind == "write" else at) and r["name"].startswith(name)), 0)
    r = hands.step({kind: n, **more}, rows, reach, lambda q: (asked.append(q), yes)[1])
    hands.time.sleep(.4)
    return r


rows = reach.rows()
print(hands.listed(rows))
ok("secrets are not in the list", not re.search("tiger|4111", hands.listed(rows)) and sum(r["secret"] for r in rows) == 1)
ok("writes a name", "written" in do("write", "Name", text="Maria Παπαδοπούλου", replace=True) and now()["name"] == "Maria Παπαδοπούλου")
ok("keeps a long text after a no", "refused" in do("write", "Note", text="x", replace=True) and "with care" in now()["note"] and len(asked) == 1)
ok("adds to a text without a question", "written" in do("write", "Note", text=" Called on Monday.") and "Called on Monday." in now()["note"] and "with care" in now()["note"] and len(asked) == 1)
ok("ticks a box", "pressed" in do("press", "Newsletter") and now()["news"])
ok("saves without a question", "pressed" in do("press", "Save") and now()["pressed"] == ["Save"] and len(asked) == 1)
ok("Send waits for a yes, and a no holds", "refused" in do("press", "Send") and now()["pressed"] == ["Save"] and "Send" in asked[-1])
ok("Send after a yes", "pressed" in do("press", "Send", yes=True) and now()["pressed"][-1] == "Send")
ok("Pay is never pressed, also with a yes", "refused" in do("press", "Pay now", yes=True) and "Pay now" not in now()["pressed"])
ok("a menu entry is pressed directly", "pressed" in do("press", "File > Save", at="menu") and now()["pressed"][-1] == "Save")
ok("a menu entry that deletes asks", "refused" in do("press", "File > Delete card", at="menu") and "Delete card" not in now()["pressed"])
ok("a question opens", "pressed" in do("press", "Clean up"))
rows, k = reach.rows(), len(asked)
ok("its OK asks, because it deletes", any("Delete all" in r["name"] for r in rows) and "refused" in do("press", "Go on") and len(asked) == k + 1 and "answer -5" not in now()["pressed"])
rows = reach.rows()
s = next(i for i, r in enumerate(rows, 1) if r["secret"])
ok("the password field is left alone", "refused" in hands.step({"write": s, "text": "abc"}, rows, reach, lambda q: True) and now()["secret"] == "")
ok("Cancel is free", "pressed" in do("press", "Cancel") and len(asked) == k + 1)
ok("only the chosen window", not any("Second" in r["name"] for r in reach.rows()))
rows = reach.rows()
c = next(i for i, r in enumerate(rows, 1) if r.get("label") == "Card number")
ok("a field named only by its label is protected", "refused" in hands.step({"write": c, "text": "5"}, rows, reach, lambda q: True))
ok("a card number is never written", "refused" in do("write", "Name", text="4111 1111 1111 1111", replace=True))
V = "4111 1111 1111 1111"
ok("a card number is found among other digits", all(hands.card(hands.even(t)) for t in (V, V + " 123", V + " 12/28 123", "7 " + V, "99" + V.replace(" ", ""), V.replace(" ", "") + "123", "12" + V, "3782 822463 10005", "9792 0303 9444 0796", "8171 9999 2766 0000", "1354 1234 5678 911"))
   and not any(hands.card(t) for t in ("on 28/12/2026 at 10.30", "+30 210 1234567", "order 123456", "28/12/2026 10.30 11.45", "0000 0000 0000 0000")))


def later(change, n, **how):
    """The window changes while the question stands there."""
    real = reach.rows
    seen = [0]

    def rows_():
        seen[0] += 1
        out = real()
        return change(out) if seen[0] > how.get("after", 1) else out
    was, reach.rows = real(), rows_
    try:
        return hands.step(how["step"](n), was, reach, lambda q: True)
    finally:
        reach.rows = real


f = next(i for i, r in enumerate(rows, 1) if r["name"] == "Name")
secret = lambda some: [{**r, "secret": True} if r["name"] == "Name" else r for r in some]
ok("a field that became one for a password is left alone", "refused" in later(secret, f, after=0, step=lambda n: {"write": n, "text": "abc", "replace": True}) and "abc" not in now()["name"])
send = next(i for i, r in enumerate(rows, 1) if r["name"] == "Send")
asks = lambda words: lambda some: [{**r, "dialog": True} if r["name"] == "Send" else r for r in some] + [{**some[0], "kind": "text", "name": words, "top": next(r["top"] for r in some if r["name"] == "Send"), "el": None, "id": ("", words)}]
k = len(now()["pressed"])
ok("a yes does not count when the button now answers another question", "refused" in later(asks("Really all 900 people?"), send, step=lambda n: {"press": n}) and len(now()["pressed"]) == k)
row = next(r for r in asks("Send it to all 900 people?")(rows) if r["name"] == "Send")
box = lambda name, words, dialog: hands.why({"name": name, "kind": "button", "dialog": dialog, "top": 1}, [{"kind": "text", "name": words, "top": 1}])
ok("Confirm beside a payment is for the person", box("Confirm", "Total 900 euros. Payment by card", False)[1] and not box("Submit", "Your feedback", False)[1])
ok("a long question of a dialog is for the person", box("Send", "Nice words. " * 60 + "All your files will be deleted", True)[1])
ok("a shortened text keeps the words that matter", "deleted" in box("Submit", "Nice words. " * 60 + "All your files will be deleted", False)[0] and "[…]" in box("Submit", "Nice words. " * 60 + "All your files will be deleted", False)[0])
ok("the question shows what the dialog asks", "900 people" in hands.why(row, asks("Send it to all 900 people?")(rows))[0])
n = next(i for i, r in enumerate(rows, 1) if r["name"] == "Send")
before = len(now()["pressed"])
got = [do("write", "Name", text=t, replace=True) for t in ("4111\u20091111\u20091111\u20091111", "4111\u200b1111\u200b1111\u200b1111", "4111\x011111\x011111\x011111", "4111‑1111‑1111‑1111", "4111.1111.1111.1111")]
ok(f"a card number is found behind odd spaces {got}", all("refused" in x for x in got) and "1111" not in now()["name"])
ok("words for Claude are masked everywhere", all(hands.mask(*x) == "(hidden)" for x in (("Password: tiger42", "button"), ("PIN 4921",), ("4111 1111 1111 1111", "menu"), ("your code is a password",))) and hands.mask("Change password", "button") == "Change password")
real, reach.same = reach.same, lambda r, n=[0]: (n.__setitem__(0, n[0] + 1), n[0] < 2)[1]
r = hands.step({"press": n}, rows, reach, lambda q: True)
ok(f"a yes does not count when the button changed meanwhile ({r})", "pressed" not in r and len(now()["pressed"]) == before)
reach.same = real


def off():
    raise hands.Stop("switched off")


try:
    hands.step({"press": n}, rows, reach, lambda q: True, off)
    ok("switching it off holds, also after the yes", False)
except hands.Stop:
    ok("switching it off holds, also after the yes", len(now()["pressed"]) == before)
no, seen = lambda q: (seen.append(q), False)[1], []
name = next(i for i, r in enumerate(rows, 1) if r["name"] == "Name")
ok("words of somebody else: every step asks", "refused" in hands.step({"write": name, "text": "x9x"}, rows, reach, no, every=True) and "refused" in hands.step({"press": next(i for i, r in enumerate(rows, 1) if r["name"] == "Save")}, rows, reach, no, every=True) and len(seen) == 2 and "Name" in seen[0] and "x9x" in seen[0] and "refused" in hands.step({"write": name, "text": "y" * 1600}, rows, reach, lambda q: True, every=True) and "x9x" not in now()["name"])
ok("numbers that are not there", all("refused" in hands.step(x, rows, reach, lambda q: True) for x in ({"press": 999}, {"press": "1"}, {"press": True}, {}, {"press": 1, "write": 2}, {"write": 0, "text": "a"})))
print("wrong:", wrong)
raise SystemExit(bool(wrong))
