"""Several commands in one line: '/web-design make a page for my café /spotify play jazz /tv netflix'. They are done one after the other, each with its own questions.
Two skills next to each other work together on the job that follows. A program may stand after the / as well: '/spotify play jazz'."""
from __future__ import annotations

import re
import threading
import time

import commands
import lang
import screen as s

MOST = 6  # more in one line are not started


def split(text: str, skills=()) -> list[str]:
    """The commands of one line in their order. A / that no command, skill or program follows stays part of the text: a path, a date, 'and/or'."""
    text = text.strip()
    if not text.startswith("/") or not text.strip("/ "):
        return [text]
    names, cuts, free = {x.lower() for x in skills}, [], False
    for m in re.finditer(r"(?:^|(?<=\s))(/\s?([^\s/]+))(?=\s|$)", text):
        name = commands.called(m[2])
        if not cuts or name or not free and (m[2].lower() in names or program(m[2])):
            cuts.append(m.start(1))
            free = name in ("create", "goal", "plan")  # what follows is a description and may name a skill
    parts = [text[a:b].strip() for a, b in zip(cuts, [*cuts[1:], len(text)])] if cuts else [text]
    out: list[str] = []
    for i, p in enumerate(parts):
        if i < len(parts) - 1:
            p = re.sub(r"[\s,;.]*(?:\b(?:και|κι|μετα|μετά|υστερα|ύστερα|επισης|επίσης|and|then|kai|meta|und|dann|et|puis|y|luego|e|poi|depois)\b[\s,]*)*$", "", p, flags=re.I)
        if p.strip("/ "):
            out.append(p)
    both: list[str] = []
    for p in reversed(out):  # '/one /two make a page': one job with two skills
        name = p[1:].strip()
        if both and name.lower() in names and (m := re.match(r"/\s?(\S+)\s+(.+)", both[-1], re.S)) and m[1].lower() in names and name.lower() != m[1].lower():
            both[-1] = f"/{m[1]} {m[2]} (+ skill {name})"
        elif not both or both[-1] != p:  # the same twice is a slip
            both.append(p)
    return both[::-1]


HELPERS = 3  # at the same time; each has a drop and a creature of its own colour
ALONE = """

(This is a whole request by itself, not a part of another one. Answer it in the language it is written in, in at most 120 words, and begin with the answer.)"""


def for_helper(part: str) -> str:
    """What a helper without hands can do while the rest goes on: a question or a search. '' for everything that needs the screen, a file or an account."""
    how = commands.parse(part)
    return how[1].strip() if how and how[0] == "ask" and len(how[1].strip()) > 3 and not s.hush(how[1]) else ""


class Helpers:
    """The questions of one line, all at the same time, each with a creature. go() comes back at once, end() waits and gives the answers."""

    def __init__(self, live, jobs: list[str], turn: int):
        import crew
        import swarm
        self.live, self.jobs, self.turn, self.out = live, jobs[:HELPERS], turn, {}
        names = [" ".join(re.sub(r"[^\w\s-]", " ", x).split()[:3])[:18] for x in self.jobs]
        self.stage, self.drops, going = crew.Stage(lang.say(f"{len(self.jobs)} ερωτήσεις μαζί", f"{len(self.jobs)} questions at once"), names), swarm.Swarm(), lambda: turn == live.turn

        def tell(i: int, what: str, mood: str) -> None:
            self.stage.send({"i": i, "what": what, "mood": mood})
            self.drops.tell(i, f"{names[i]}: {what}", mood)
        self.all = [threading.Thread(target=crew.worker, args=(i, {"name": names[i], "task": x + ALONE, "web": True}, tell, going, self.out), daemon=True) for i, x in enumerate(self.jobs)]
        crew.NOW[:] = [self.stage, self.drops]
        for t in self.all:
            t.start()

    def end(self) -> list[str]:
        """Shows the answers; returns the questions without one."""
        import coder
        import crew
        import papers
        try:
            for t in self.all:
                while t.is_alive() and self.turn == self.live.turn:
                    t.join(.2)
            if self.turn != self.live.turn:
                return []
            self.drops.close()
            self.stage.send({"end": lang.say(f"{len(self.out)} έτοιμα", f"{len(self.out)} ready")})
            time.sleep(1.4)
        finally:
            crew.NOW.clear()
            self.stage.close()
            self.drops.close()
        clean = {i: re.sub(r"(?m)^#+\s*|\*\*", "", x).strip() for i, x in self.out.items()}
        if clean:
            brief = lambda x: x if len(x) <= 230 else x[:230].rsplit(" ", 1)[0] + "…"
            text = "\n".join(f"{i + 1}. {brief(' '.join(x.split()))}" for i, x in sorted(clean.items()))
            if any(len(x) > 230 for x in clean.values()):
                f = papers.save("txt", lang.say("Απαντήσεις", "Answers"), "\n\n".join(f"{self.jobs[i]}\n{x}" for i, x in sorted(clean.items())), coder.home() / "Team")
                text += "\n" + lang.say(f"Ολόκληρες: {f}", f"In full: {f}")
            self.live.answer(text, hold=24)
        return [x for i, x in enumerate(self.jobs) if i not in self.out]


def program(name: str) -> str:
    """The real name of a program that is installed, or a site that opens by name, else ''."""
    import desk
    import voice
    want = s.plain(voice.app(name))
    want = next((b for a, b in desk.ALSO.items() if re.fullmatch(a, want)), want)
    if len(want) < 3:
        return ""
    if want in voice.SITES:
        return want
    try:
        return next((a["Name"] for a in desk.apps() if s.plain(a["Name"]) == want), "")
    except (s.Stop, OSError):
        return ""


def plain_order(which: str, job: str) -> str:
    """'/spotify play jazz' as a sentence, '' when it is no program."""
    say = lang.say
    if not (name := program(which)):
        return ""
    if not job:
        return say(f"άνοιξε το {name}", f"open {name}")
    return job if s.plain(name) == "spotify" else say(f"άνοιξε το {name} και {job}", f"open {name} and {job}")
