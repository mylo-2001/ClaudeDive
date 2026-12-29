"""The live stream without a window: drawn pictures. python stream.py APP/scripts"""
import sys
import time

sys.path.insert(0, sys.argv[1])
from PIL import Image, ImageDraw  # noqa: E402

import stream  # noqa: E402

bad = 0


def ok(what, good):
    global bad
    bad += not good
    print("ok   " if good else "WRONG", what, flush=True)


def win(*more, size=(1280, 800)):
    im = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, size[0], 40), fill=(40, 60, 90))
    for i in range(12):
        d.text((40, 80 + i * 50), f"Row {i} of a list", fill="black", font_size=22)
    for box, fill, text in more:
        d.rectangle(box, fill=fill)
        d.text((box[0] + 12, box[1] + 10), text, fill="white", font_size=30)
    return im


A, B = win(), win(((900, 500, 1100, 560), (180, 40, 40), "SAVED"))
CARET = win(((300, 80, 302, 104), "black", ""))
m = stream.Memory()
im, words, rows = m.next(1, A, ["Button 'Go' [1, 2, 3, 4]", "Edit 'Name' [5, 6, 7, 8]"])
ok("the first look is the whole window", im is A and words == "" and "Go" in rows)
im, words, rows = m.next(1, B, ["Button 'Go' [1, 2, 3, 4]", "Edit 'Name' [5, 6, 7, 8]", "Text 'SAVED' [9, 9, 9, 9]"])
ok("then only the part that changed", im is not None and im.width * im.height < 1280 * 800 * .2 and "[860, 4" in words)
ok("with only the new line of the list", "SAVED" in rows and "'Go'" not in rows)
im, words, rows = m.next(1, B, ["Button 'Go' [1, 2, 3, 4]", "Edit 'Name' [5, 6, 7, 8]"])
ok("the same picture is not sent again", im is None and "exactly" in words and "Not there any more:\nText 'SAVED'" in rows)
ok("a blinking cursor is no change", stream.part(A, CARET) == ())
ok("another size is a whole look", stream.part(A, win(size=(1000, 700))) is None)
ok("a new page is a whole look", stream.part(A, Image.new("RGB", (1280, 800), "navy")) is None)
ok("another window is a whole look", m.next(2, B, [])[1] == "")
m.begin()
ok("so is a new conversation", m.next(2, B, [])[1] == "")
n = 0
while m.next(2, B, [])[1]:
    n += 1
ok("and now and then the whole one comes again", n == m.WHOLE)

show, tops = [A], {1: "Main"}
f = stream.Flow(lambda: show[0], lambda: dict(tops), .03)
f.start()
time.sleep(.25)
f.sent()
time.sleep(.15)
ok("a window that does not move is no news", not f.between(A) and not f.news())
show[0] = B
time.sleep(.2)
show[0] = A
time.sleep(.2)
ok("a message that came and went is kept", len(f.between(A)) == 1)
ok("what is still there is not sent twice", len(f.between(B)) == 0)
tops[2] = "Error"
time.sleep(.25)
ok("a new window is news at once", f.news() == ["Error"])
f.sent()
ok("but only once", f.news() == [])
show[0] = None
time.sleep(.15)
ok("nothing is kept of a private window", not f.film and not f.between(None))
show[0] = A
end = time.time() + 10  # a slow computer may need a moment for the first picture
while not f.film and time.time() < end:
    time.sleep(.005)
t = f.film[-1][0]
f.calm(9)
ok("it says when the window came to rest", .1 < time.time() - t < 8)
f.stop()
f.join(1)
ok("it ends", not f.is_alive())
f = stream.Flow(lambda: 1 / 0)
f.start()
time.sleep(.1)
ok("a window that can not be read does not end the job", f.is_alive())
f.stop()
ok("a correction is known in several languages", all(map(stream.changes, ("όχι, το άλλο", "no, the other one", "nein, das andere", "καλύτερα μπλε"))) and not stream.changes("και μετά κλείσε το"))
for t, want in (("περίμενε λίγο", True), ("Περίμενε λίγο, θέλω να αλλάξω εγώ κάτι", True), ("wait, I want to do something myself", True), ("pause", True), ("hold on a moment", True), ("συνέχισε", False), ("ωραία, συνέχισε από εδώ", False),
                ("go on", False), ("περίμενε, το άλλο κουμπί εννοώ", None), ("όχι, περίμενε το άλλο", None), ("wait, the other", None), ("κάνε το μπλε", None), ("continue with the second page", None), ("weiter", False)):
    ok(f"{t!r} is {want}", stream.held(t) is want)
print("wrong:", bad)
sys.exit(bool(bad))
