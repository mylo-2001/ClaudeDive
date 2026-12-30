"""Runs in the Python of LibreOffice and speaks with the LibreOffice that is open: suite_uno.py PIPE. One line of JSON comes in, one goes out.
What comes in is only ever put into cells, slides and text, never run. A document that holds something is not touched without the word of the person. Nothing is saved, printed or sent."""
import json
import re
import sys
import time

try:
    import uno
    from com.sun.star.awt import Point, Size
except ImportError:  # outside LibreOffice: older versions load every file once before they update
    uno = Point = Size = None

CELLS = 1 | 2 | 4 | 16  # numbers, dates, words, formulas
NEW = {"sheet": "scalc", "slides": "simpress", "doc": "swriter"}
SORT = {"sheet": "com.sun.star.sheet.SpreadsheetDocument", "slides": "com.sun.star.presentation.PresentationDocument", "doc": "com.sun.star.text.TextDocument", "change": "com.sun.star.text.TextDocument"}
STYLE = {"h": "Heading 1", "h2": "Heading 2", "p": "Text body", "li": "Text body"}


def reach(pipe):
    here = uno.getComponentContext()
    find = here.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", here)
    end = time.time() + 20
    while True:
        try:
            there = find.resolve("uno:pipe,name=%s;urp;StarOffice.ComponentContext" % pipe)
            return there.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", there)
        except Exception:
            if time.time() > end:
                raise
            time.sleep(.2)


def formula(t):
    """As it is written for Excel: LibreOffice wants ; between the values and a . after the name of a sheet. Words in quotes stay."""
    out, deep = [], 0
    for part in re.split(r"(\"[^\"]*\"|'[^']*'!|\{[^}]*\})", t):
        if part[:1] == "'" and part[-1:] == "!":
            out.append("$" + part[:-1] + ".")
        elif part[:1] in ("\"", "{"):
            out.append(part)
        else:
            out.append(re.sub(r"(?<![\w.$#])([^\W\d]\w*)!", r"$\1.", part).replace(",", ";"))
    return "".join(out)


def title_of(doc):
    try:
        return doc.CurrentController.Frame.Title
    except Exception:
        return ""


def chosen(desk, sort, title):
    """The document in the window the person chose, or None when it is of another kind."""
    some, same, near = desk.Components.createEnumeration(), [], []
    while title and some.hasMoreElements():
        doc = some.nextElement()
        name = title_of(doc) if hasattr(doc, "supportsService") else ""
        if name and title == name:
            same.append(doc)
        elif name and title.startswith(name) and title[len(name):].lstrip()[:1] in ("-", "\u2013", "\u2014"):  # the name of the program stands after it; "Untitled 10" is not "Untitled 1"
            near.append(doc)
    fit = same or near
    if len(fit) > 1:
        raise RuntimeError("TWO")
    if not fit or not fit[0].supportsService(SORT[sort]) or getattr(fit[0], "isReadonly", bool)():
        return None
    return fit[0]


def fresh(desk, sort):
    return desk.loadComponentFromURL("private:factory/" + NEW[sort], "_blank", 0, ())


def colour(h):
    return int(h[1:], 16)


class Step:
    """Everything of one step is one entry in the undo list of the person."""
    def __init__(self, doc, name, more=0):
        self.doc, self.list, self.name, self.more = doc, doc.getUndoManager(), name, more  # more: slides we put at the end

    def __enter__(self):
        self.list.enterUndoContext(self.name)

    def __exit__(self, kind, *more):
        self.list.leaveUndoContext()
        if kind and self.list.isUndoPossible() and self.list.getCurrentUndoActionTitle() == self.name:
            self.undo()  # never half of it

    def back(self):
        if not self.list.isUndoPossible() or self.list.getCurrentUndoActionTitle() != self.name:
            return False  # the person went on working after it
        self.undo()
        return True

    def undo(self):
        """LibreOffice does not note a new slide from outside in its list, so ours, empty by now, go away here. Ours was the last change, so they still are the last slides."""
        self.list.undo()
        if self.more:
            self.list.lock()
            try:
                for _ in range(min(self.more, self.doc.DrawPages.Count - 1)):
                    self.doc.DrawPages.remove(self.doc.DrawPages.getByIndex(self.doc.DrawPages.Count - 1))
            finally:
                self.list.unlock()
            self.list.clearRedo()  # it would write on slides that are gone


def sheet(desk, j, n):
    doc, new = chosen(desk, "sheet", j["title"]), False
    rows, wide = j["rows"], max(map(len, j["rows"]))
    where = lambda d: d.CurrentController.ActiveSheet

    def part(s):
        a = s.getCellRangeByName(j["at"]).RangeAddress
        return s.getCellRangeByPosition(a.StartColumn, a.StartRow, a.StartColumn + wide - 1, a.StartRow + len(rows) - 1)
    if doc and not j["here"] and where(doc).queryContentCells(CELLS).Count:
        doc = None
    if doc and part(where(doc)).queryContentCells(CELLS).Count and not j["over"]:
        raise ValueError("FULL")
    if not doc:
        doc, new = fresh(desk, "sheet"), True
    r, step, bad = part(where(doc)), Step(doc, n), 0
    with step:
        for y, row in enumerate(rows):
            for x, v in enumerate(row):
                c = r.getCellByPosition(x, y)
                if v is None:
                    continue
                if isinstance(v, bool):
                    c.setFormula("=TRUE()" if v else "=FALSE()")
                elif isinstance(v, (int, float)):
                    c.setValue(v)
                elif v[:1] == "=":
                    c.setFormula(formula(v))
                else:
                    c.setString(v)
        if j["head"]:
            top = r.getCellRangeByPosition(0, 0, wide - 1, 0)
            top.CharWeight, top.CellBackColor, top.CharColor = 150.0, colour(j["color"]), 0xFFFFFF
        r.Columns.OptimalWidth = True
    for y in range(len(rows)):
        for x in range(wide):
            bad += r.getCellByPosition(x, y).getError() != 0
    return doc, new, bad, step


def slides(desk, j, n):
    doc, new = chosen(desk, "slides", j["title"]), False
    words = lambda p: [p.getByIndex(i).String for i in range(p.Count) if hasattr(p.getByIndex(i), "String") and not p.getByIndex(i).IsEmptyPresentationObject] if p.Count else []

    def used(p):
        for i in range(p.Count):
            q = p.getByIndex(i)
            if not getattr(q, "IsEmptyPresentationObject", False):
                return True
        return False
    pages = doc.DrawPages if doc else None
    empty = doc and not any(used(pages.getByIndex(i)) for i in range(pages.Count))
    if doc and not j["here"] and not empty:
        doc = None
    if not doc:
        doc, new, empty = fresh(desk, "slides"), True, True
    pages, step, col = doc.DrawPages, Step(doc, n), colour(j["color"])
    with step:
        for i, q in enumerate(j["slides"]):
            cover = empty and i == 0
            if not cover:
                pages.insertNewByIndex(pages.Count - 1)
                step.more += 1
            p = pages.getByIndex(0 if cover else pages.Count - 1)
            p.Layout = 0 if cover else 1  # cover, or title and points
            head, body = p.getByIndex(0), p.getByIndex(1)
            head.String, body.String = q["title"], "\n".join(q["points"])
            head.CharWeight = 150.0
            if cover:
                b = doc.createInstance("com.sun.star.drawing.Background")
                b.FillStyle, b.FillColor = uno.Enum("com.sun.star.drawing.FillStyle", "SOLID"), col
                p.Background, head.CharColor, body.CharColor = b, 0xFFFFFF, 0xFFFFFF
            else:
                head.CharColor = col
                bar = doc.createInstance("com.sun.star.drawing.RectangleShape")
                bar.Position, bar.Size = Point(0, 0), Size(420, p.Height)
                p.add(bar)
                bar.FillStyle, bar.FillColor, bar.LineStyle = uno.Enum("com.sun.star.drawing.FillStyle", "SOLID"), col, uno.Enum("com.sun.star.drawing.LineStyle", "NONE")
        doc.CurrentController.setCurrentPage(pages.getByIndex(pages.Count - len(j["slides"])))
    return doc, new, 0, step


def text(desk, j, n):
    doc, new = chosen(desk, "doc", j["title"]), False
    full = lambda d: d.Text.String.strip() or d.TextTables.Count or d.GraphicObjects.Count or d.TextFrames.Count
    if doc and not j["here"] and full(doc):
        doc = None
    if not doc:
        doc, new = fresh(desk, "doc"), True
    t, step = doc.Text, Step(doc, n)
    with step:
        c = t.createTextCursor()
        c.gotoEnd(False)
        begin = bool(full(doc))
        for i, q in enumerate(j["parts"]):
            if i or begin:
                t.insertControlCharacter(c, 0, False)  # a new paragraph
            c.ParaStyleName = STYLE[q["as"]]
            c.NumberingStyleName = "List 1" if q["as"] == "li" else ""
            t.insertString(c, q["text"].replace("\r", ""), False)
    return doc, new, 0, step


def change(desk, j, n):
    doc = chosen(desk, "change", j["title"])
    if not doc:
        raise ValueError("NONE")
    d, step = doc.createReplaceDescriptor(), Step(doc, n)
    d.SearchString, d.ReplaceString, d.SearchCaseSensitive = j["old"], j["new"], True
    with step:
        hits = doc.replaceAll(d)
    if not hits:
        raise ValueError("NONE")
    return doc, False, 0, step


def back(desk, name, more=0):
    """The document whose last change is this one of ours. When the person went on working after it, there is none."""
    some = desk.Components.createEnumeration()
    while some.hasMoreElements():
        doc = some.nextElement()
        if hasattr(doc, "getUndoManager") and Step(doc, name, more).back():
            return True
    return False


def main():
    desk = reach(sys.stdin.readline().strip())  # not among the words it was started with: others on this computer can read those
    sys.stdout.write('{"ready": true}\n')
    sys.stdout.flush()
    for line in sys.stdin:
        try:
            j = json.loads(line)
            if j["do"] == "back":
                got = {"ok": back(desk, j["name"], j.get("more", 0)), "why": "GONE"}
            else:
                doc, new, bad, step = {"sheet": sheet, "slides": slides, "doc": text, "change": change}[j["do"]](desk, j, j["name"])
                got = {"ok": True, "new": new, "bad": bad, "name": title_of(doc)[:120], "title": title_of(doc), "more": step.more}
        except Exception as e:
            got = {"ok": False, "why": str(e)[:300] or type(e).__name__}
        sys.stdout.write(json.dumps(got) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
