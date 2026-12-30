"""Tables, slides and texts in a real LibreOffice: what goes in, what is refused, and that it can be put back. A second look through a line of its own says what is really in the documents."""
import json
import pathlib
import subprocess
import sys
import tempfile
import time

APP, OUT = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
sys.path.insert(0, APP)
sys.argv = ["suite"]
import suite  # noqa: E402
import unix  # noqa: E402

wrong = 0


def ok(what, good, more=""):
    global wrong
    wrong += not good
    print("ok   " if good else "WRONG", what, "" if good else more, flush=True)


LOOK = r'''
import json, sys, time, uno
c = uno.getComponentContext(); r = c.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", c)
for i in range(100):
    try: t = r.resolve("uno:pipe,name=%s;urp;StarOffice.ComponentContext" % sys.argv[1]); break
    except Exception: time.sleep(.2)
d = t.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", t); out = []
e = d.Components.createEnumeration()
while e.hasMoreElements():
    x = e.nextElement()
    if not hasattr(x, "supportsService"): continue
    o = {"title": x.CurrentController.Frame.Title, "url": x.URL}
    if x.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
        s = x.CurrentController.ActiveSheet; o["cells"] = [[s.getCellByPosition(a, b).String for a in range(4)] for b in range(7)]; o["formula"] = s.getCellByPosition(1, 3).Formula; o["bold"] = s.getCellByPosition(0, 0).CharWeight; o["sort"] = "sheet"
    elif x.supportsService("com.sun.star.presentation.PresentationDocument"):
        o["sort"] = "slides"; o["pages"] = [[p.getByIndex(i).String for i in range(p.Count) if hasattr(p.getByIndex(i), "String")] for p in (x.DrawPages.getByIndex(n) for n in range(x.DrawPages.Count))]
    elif x.supportsService("com.sun.star.text.TextDocument"):
        o["sort"] = "doc"; o["text"] = x.Text.String; q = x.Text.createEnumeration(); o["styles"] = []
        while q.hasMoreElements(): z = q.nextElement(); o["styles"].append(z.ParaStyleName)
    else: continue
    out.append(o)
print(json.dumps(out))
'''
kind = lambda k: "soffice" in k.lower() or "libreoffice" in k.lower()
d = unix.reader()


def window(title, wait=90):
    end = time.time() + wait
    while time.time() < end:
        for h in d.windows():
            if kind(d.exe(h)) and title in d.title(h):
                return h
        time.sleep(.5)
    return None


soffice = "/Applications/LibreOffice.app/Contents/MacOS/soffice" if suite.MAC else "soffice"
home = pathlib.Path(tempfile.mkdtemp())
(home / "prices.csv").write_text("Old,1\nTable,2\n")
(home / "letter.txt").write_text("Dear Anna,\nthe red house costs 100. The red door is new.\n")
first = subprocess.Popen([soffice, "--norestore", "--nologo", "--calc"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
h = window("Calc") or window("Untitled", 20)
ok("LibreOffice is open", h, [(d.exe(x), d.title(x)) for x in d.windows()])
if not h:
    print("wrong:", wrong, flush=True)
    raise SystemExit
time.sleep(4)
one = suite.Suite(d.pid_of(h), lambda: d.title(h))
ok("there is a way in", one.where, d.pid_of(h))
print("--   ", one.where, d.title(h))


def look() -> list:
    name = "look" + str(time.time_ns())
    subprocess.Popen([one.where[0], f"--accept=pipe,name={name};urp;", "--norestore", "--nodefault"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    r = subprocess.run([one.where[1], *suite.flags(one.where[1]), "-c", LOOK, name], capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout)
    except ValueError:
        print("look", r.stdout[:200], r.stderr[-600:])
        return []


def picture(name):
    subprocess.run(["screencapture", "-x", str(OUT / f"{name}.png")] if suite.MAC else ["import", "-window", "root", str(OUT / f"{name}.png")], check=False)


of = lambda some, sort: [x for x in some if x["sort"] == sort]
table = {"sheet": [["Προϊόν", "Τιμή"], ["Καφές", 3.5], ["Τσάι, \"μαύρο\"", 2], ["Σύνολο", "=SUM(B2,B3)"], ["=1/0", "+30 210"]], "at": "A1", "head": True}
t = time.time()
r = one.do(table, "φτιάξε έναν πίνακα με τιμές")
print("--   ", r, round(time.time() - t, 1), "s")
got = of(look(), "sheet")
ok("the table went into the empty sheet", "open document" in r and len(got) == 1 and got[0]["cells"][1][:2] == ["Καφές", "3.5"] and got[0]["cells"][2][0] == 'Τσάι, "μαύρο"', (r, got))
ok("a formula with commas counts", got and got[0]["cells"][3][1] == "5.5", got)
ok("a phone number stays words", got and got[0]["cells"][4][1] == "+30 210", got)
ok("it says which cells are wrong", "1 cells show an error" in r, r)
ok("the first row is bold", got and got[0]["bold"] == 150, got)
picture("suite1")
r = one.do({"sheet": [["x"]], "at": "A2"}, "και κάτι άλλο εδώ")
ok("cells that hold something are not touched", "nothing was written" in r and of(look(), "sheet")[0]["cells"][1][0] == "Καφές", r)
for f in ("=WEBSERVICE(\"http://127.0.0.1/\")", "='file:///etc/passwd'#$Sheet1.A1", "=HYPERLINK(\"x\")", "=DDE(\"a\";\"b\";\"c\")"):
    r = one.do({"sheet": [[f]], "at": "D7"}, "εδώ")
    ok("a formula that reaches out: " + f[:14], r.startswith("refused"), r)
before = of(look(), "sheet")
ok("put back", one.ways[-1][1]() and not any(any(x) for x in of(look(), "sheet")[0]["cells"]), of(look(), "sheet"))
ok("a second time there is nothing to put back", not one.ways[-1][1]())

one.do(table, "πίνακας")
two = suite.Suite(d.pid_of(h), lambda: d.title(h))  # another job: the sheet is not empty any more
r = two.do({"sheet": [["Νέο", 1]]}, "φτιάξε πίνακα")
got = of(look(), "sheet")
ok("a sheet that holds something stays, a new one opens", "a new document" in r and len(got) == 2 and any(x["cells"][0][:2] == ["Νέο", "1"] for x in got) and any(x["cells"][1][0] == "Καφές" for x in got), (r, got))
r = two.do({"slides": [{"title": "Καφετέρια", "points": ["Μικρή παρουσίαση"]}, {"title": "Γιατί", "points": ["Καλός καφές", "Ήσυχο μέρος"]}, {"title": "Τιμές", "points": ["3,50"]}], "color": "#2F6B4F"}, "παρουσίαση")
got = of(look(), "slides")
ok("slides", len(got) == 1 and len(got[0]["pages"]) == 3 and got[0]["pages"][0][:2] == ["Καφετέρια", "Μικρή παρουσίαση"] and "Ήσυχο μέρος" in got[0]["pages"][1][1], (r, got))
time.sleep(2)
picture("suite2")
r = two.do({"doc": [{"as": "h", "text": "Επιστολή"}, {"as": "p", "text": "Αγαπητή Άννα,"}, {"as": "li", "text": "ένα"}, {"as": "li", "text": "δύο"}]}, "γράμμα")
got = of(look(), "doc")
ok("a text with its styles", len(got) == 1 and got[0]["text"].split() == ["Επιστολή", "Αγαπητή", "Άννα,", "ένα", "δύο"] and got[0]["styles"][0] == "Heading 1", (r, got))
time.sleep(1)
picture("suite3")
asked = []
r = two.do({"change": "Άννα", "to": "Μαρία"}, "άλλαξε το όνομα", lambda t: asked.append(t))
ok("words change only after a yes", "said no" in r and "Άννα" in asked[0] and "Μαρία" in asked[0] and "Άννα" in of(look(), "doc")[0]["text"], (r, asked))
r = two.do({"change": "Άννα", "to": "Μαρία"}, "άλλαξε το Άννα σε Μαρία", lambda t: asked.append(t))
ok("they said both words themselves: no question", len(asked) == 1, asked)
ok("words change everywhere", "Μαρία" in of(look(), "doc")[0]["text"], r)
ok("and go back", two.ways[-1][1]() and "Άννα" in of(look(), "doc")[0]["text"])
ok("words that are not there", "not in the open text" in two.do({"change": "κάστρο", "to": "x"}, "", lambda t: True))
r = one.do({"sheet": [["=INDIRECT(\"'file:/\"&\"/etc/passwd'#$a.A1\")"]], "at": "D9"}, "εδώ")
ok("a formula that builds an address", "reaches out" in r, r)
three = suite.Suite(d.pid_of(h), lambda: one.title())
r = three.do({"sheet": [["x"]], "at": "A2", "over": True}, "γράψε από πάνω εδώ", lambda t: False)
ok("written over only after a yes", "said no" in r and "Καφές" in str(of(look(), "sheet")), r)
ok("nothing was saved", not any(x["url"] for x in look()), look())
import signal  # noqa: E402
one.close(), two.close()
time.sleep(4)
if not suite.MAC:
    left = [str(x) for x in pathlib.Path("/tmp").glob("OSL_PIPE_*claudedive*")]
    ok("the way in is closed after the job", not left, left)
ok("it can be put back after the job too", "Καφές" in str(of(look(), "sheet")) and two.ways[1][1]() and [len(x["pages"]) for x in of(look(), "slides")] == [1] and "Καφετέρια" not in str(look()) and two.p is None, of(look(), "slides"))
unix.os.kill(d.pid_of(h), signal.SIGKILL)  # ours, started above
print("wrong:", wrong, flush=True)
unix.os._exit(0)
