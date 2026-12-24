"""Presentation: next, back, slide 5, black screen, how long have I talked. PowerPoint is asked directly, so neither mouse nor keyboard is touched;
slides in a browser or a PDF get the arrow keys."""
from __future__ import annotations

import re
import subprocess
import threading
import time

import laptop
import screen as s

say = laptop.say
NUM = {w: i for i, ws in enumerate(("ενα μια πρωτη", "δυο δευτερη", "τρια τρεισ τριτη", "τεσσερα τεσσερισ τεταρτη", "πεντε πεμπτη", "εξι εκτη", "εφτα επτα εβδομη", "οχτω οκτω ογδοη", "εννεα εννια ενατη",
                                    "δεκα δεκατη", "εντεκα ενδεκατη", "δωδεκα δωδεκατη"), 1) for w in ws.split()}
SLIDE = r"(?:διαφανεια|σλαιντ|slide)"
# One line in, one line out. Only these words reach PowerPoint.
SHELL = r"""
$ErrorActionPreference='Stop'
while($null -ne ($l=[Console]::In.ReadLine())){
 try{
  $a=[Runtime.InteropServices.Marshal]::GetActiveObject('PowerPoint.Application'); $w=$l.Split(' ')
  if($w[0] -eq 'start'){ if($a.SlideShowWindows.Count -eq 0){ [void]$a.ActivePresentation.SlideShowSettings.Run() } }
  $v=$a.SlideShowWindows.Item(1).View
  switch($w[0]){ 'next'{$v.Next()} 'back'{$v.Previous()} 'go'{$v.GotoSlide([int]$w[1])} 'first'{$v.First()} 'last'{$v.Last()}
   'black'{ if($v.State -eq 3){$v.State=1}else{$v.State=3} } 'end'{$v.Exit(); [Console]::Out.WriteLine('ok 0 0'); continue} }
  $n=0; try{$n=$v.Slide.SlideIndex}catch{}
  [Console]::Out.WriteLine("ok $n $($a.SlideShowWindows.Item(1).Presentation.Slides.Count)")
 }catch{ [Console]::Out.WriteLine('no') }
}
"""


def parse(t: str) -> str | None:
    """What starts it, from anywhere."""
    t = t.strip(" .!;,·")
    if re.fullmatch(r"(?:claude )?(?:ξεκινα|ξεκινησε|αρχισε|βαλε|ανοιξε|start)(?: μου)?(?: την?| μια| the)? (?:παρουσιαση|λειτουργια παρουσιασησ|presentation)", t):
        return "start"
    return None


def quick(t: str) -> str | None:
    """What counts only while a presentation runs."""
    t = re.sub(r"^(?:claude|κλοντ|κλωντ|και|λοιπον|παμε)[\s,]+", "", t.strip(" .!;,·?"))
    if re.fullmatch(rf"(?:(?:στην?|την?|πηγαινε|παμε|βαλε|go to|the) )*(?:επομεν[ηο]|παρακατω|next)(?: {SLIDE})?|αλλαξε {SLIDE}|προχωρα", t):
        return "next"
    if re.fullmatch(rf"(?:(?:στην?|την?|πηγαινε|παμε|βαλε|γυρνα|go|the) )*(?:προηγουμεν[ηο]|πισω|previous|back)(?: {SLIDE})?|μια πισω", t):
        return "back"
    if re.fullmatch(rf"(?:(?:στην?|την?|πηγαινε|παμε|γυρνα|go to|the) )*(?:αρχη|πρωτη|first)(?: {SLIDE})?", t):
        return "first"
    if re.fullmatch(rf"(?:(?:στην?|την?|πηγαινε|παμε|go to|the) )*(?:τελευταια|last)(?: {SLIDE})?", t):
        return "last"
    if m := re.fullmatch(rf"(?:(?:στην?|στο|την?|πηγαινε|παμε|βαλε|δειξε|γυρνα|go to|the) )*(?:{SLIDE}(?: νουμερο| number)? (\w+)|(\w+) {SLIDE})", t):
        w = m[1] or m[2]
        if n := int(w) if w.isdigit() else NUM.get(w, 0):
            return f"go {n}"
    if re.fullmatch(r"(?:βαλε |κανε )?(?:μαυρη|μαυρισε)(?: την?)?(?: οθονη)?|(?:βγαλε|ανοιξε|δειξε) (?:την? )?(?:μαυρη οθονη|παλι|εικονα)|black(?: screen)?", t):
        return "black"
    if re.fullmatch(r"(?:ποση ωρα (?:μιλαω|εχω|περασε|παρουσιαζω)|σε ποια (?:διαφανεια|slide) ειμαι|ποσεσ (?:διαφανειεσ|slides) (?:εμειναν|μενουν)|how long)", t):
        return "time"
    if re.fullmatch(r"(?:τελοσ|τελειωσε|κλεισε|σταματα|end|stop)(?: την?| τησ| the)?(?: παρουσιαση[σ]?| presentation)", t):
        return "end"
    return None


class Slides:
    def __init__(self, live):
        self.live, self.on, self.since, self.p, self.h = live, False, 0.0, None, 0

    def ask(self, line: str) -> tuple[int, int] | None:
        """(slide, how many) from PowerPoint, or None when it shows nothing."""
        if not self.p or self.p.poll() is not None:
            self.p = s.tie(subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", SHELL], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                            encoding="utf-8", creationflags=0x08000000))
        got: list[str] = []
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        t = threading.Thread(target=lambda p=self.p: got.append(p.stdout.readline()), daemon=True)
        t.start()
        t.join(12)
        if not got:
            self.p.kill()
            raise s.Stop(say("Το PowerPoint δεν απαντά", "PowerPoint does not answer"))
        m = re.match(r"ok (\d+) (\d+)", got[0])
        return (int(m[1]), int(m[2])) if m else None

    def begin(self) -> str:
        at = self.ask("start") if any(s.exe(h) == "powerpnt" for h in s.windows()) else None
        self.h = 0 if at else self.live.target()
        if not at and s.exe(self.h) not in s.BROWSERS and not s.title(self.h).lower().endswith((".pdf", "reader")):
            raise s.Stop(say("Άνοιξε πρώτα την παρουσίαση, στο PowerPoint ή στον browser", "Open the presentation first, in PowerPoint or the browser"))
        self.on, self.since = True, time.time()
        return say("Έτοιμο. Πες «επόμενη», «πίσω», «διαφάνεια 5», «μαύρη οθόνη», «τέλος παρουσίασης».", "Ready. Say “next”, “back”, “slide 5”, “black screen”, “end presentation”.")

    def do(self, how: str) -> str:
        """What to say, mostly nothing: people are watching."""
        if how == "time":
            at, m = None if self.h else self.ask("where"), int(time.time() - self.since)
            return f"{m // 60}:{m % 60:02}" + (say(f" · διαφάνεια {at[0]} από {at[1]}", f" · slide {at[0]} of {at[1]}") if at and at[0] else "")
        if self.h:
            keys = {"next": "right", "back": "left", "first": "home", "last": "end", "end": "esc"}.get(how)
            if how.startswith("go ") or how == "black":
                raise s.Stop(say("Αυτό γίνεται μόνο στο PowerPoint", "Only PowerPoint can do that"))
            self.on = how != "end"
            self.live.step(self.h, {"keys": keys})
            return ""
        if how.startswith("go ") and (at := self.ask("where")) and int(how[3:]) > at[1]:
            raise s.Stop(say(f"Έχει μόνο {at[1]} διαφάνειες", f"There are only {at[1]} slides"))
        at = self.ask(how)
        if how == "end" or not at:
            self.close()
            return "" if how == "end" else say("Η παρουσίαση έχει κλείσει", "The presentation is closed")
        return ""

    def close(self) -> None:
        self.on = False
        if self.p:
            self.p.kill()
        self.p = None
