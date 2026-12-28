"""/tour: five small things to try, in the programs the person has open. Each card says one thing to type or say; doing it, or "next", brings the following one."""
from __future__ import annotations

import re
import time

import lang
import screen as s

say = lang.say


def steps() -> list[tuple[str, str]]:
    """(what it shows, what to try). The words fit what is open now."""
    there = {s.exe(h) for h in s.windows()}
    act = (say("δυνάμωσε το Spotify", "turn Spotify up") if "spotify" in there else say("χαμήλωσε τον ήχο", "turn the sound down"))
    look = (say("εξήγησέ μου αυτόν τον πίνακα", "explain this table to me") if "excel" in there else say("τι βλέπεις στο παράθυρο;", "what do you see in the window?"))
    return [(say("Βλέπω το παράθυρο που έχεις μπροστά, όταν με ρωτάς.", "I see the window in front, when you ask."), look),
            (say("Κάνω πράγματα στα προγράμματά σου, με φωνή ή γράψιμο.", "I do things in your programs, by voice or typing."), act),
            (say("Ό,τι αλλάζω, συνήθως γυρίζει πίσω.", "What I change can usually be put back."), say("όπως ήταν πριν", "put it back")),
            (say("Με το / βλέπεις όλες τις εντολές και τα skills σου.", "With / you see all commands and your skills."), "/" + say("βοήθεια", "help")),
            (say("Εσύ έχεις τον έλεγχο: κουνάς το ποντίκι ή πατάς δύο φορές Esc και σταματάω. Πριν στείλω ή σβήσω κάτι, ρωτάω.", "You are in charge: move the mouse or press Esc twice and I stop. Before I send or delete anything I ask."), say("άδειες", "permissions"))]


def card(live) -> None:
    n, some = live.tour
    what, words = some[n]
    live.answer(f"{n + 1}/{len(some)}  {what}\n" + say(f"Δοκίμασε: «{words}»\n«επόμενο» για το επόμενο, «τέλος» για να κλείσει", f"Try: “{words}”\n“next” goes on, “end” closes it"), hold=60)


def do(live, text: str) -> None:
    if re.match(r"(?:off|stop|end|τελοσ|κλεισ\w*|σταματ\w*)\b", s.plain(text).strip()):
        return over(live)
    live.tour, live.keep["toured"] = (0, steps()), True
    live.save()
    card(live)


def over(live) -> None:
    live.tour = None
    live.answer(say("Αυτά για αρχή! Η ξενάγηση ξανανοίγει με /ξενάγηση.\nΤι θέλεις να κάνουμε πρώτο;", "That is it for a start! /tour opens it again.\nWhat shall we do first?"), hold=14)


def reply(live, text: str) -> bool:
    """'next' and 'end' belong to the tour while it is open."""
    t = s.plain(text).strip(" .!;?")
    if re.fullmatch(r"(?:claude )?(?:επομενο|παμε στο επομενο|συνεχισε|next|go on|epomeno|weiter|suivant|siguiente|avanti|seguinte)", t):
        go_on(live)
    elif re.fullmatch(r"(?:claude )?(?:τελοσ|κλεισε (?:την )?ξεναγηση|αρκει|end|stop|telos|ende|fin|fine|fim)", t):
        over(live)
    else:
        return False
    return True


def go_on(live) -> None:
    n, some = live.tour
    if n + 1 >= len(some):
        return over(live)
    live.tour = (n + 1, some)
    card(live)


def after(live, seconds: float = 6) -> None:
    """They tried something: the next card comes when they had time to see what happened."""
    if not live.tour or getattr(live, "tour_waits", False):
        return
    import threading
    at, live.tour_waits = live.tour, True

    def later() -> None:
        end = time.time() + seconds
        while time.time() < end or live.busy or live.panel and live.panel.poll() is None:
            time.sleep(0.2)
        live.tour_waits = False
        if live.tour is at and live.on:
            go_on(live)
    threading.Thread(target=later, daemon=True).start()


def offer(live) -> None:
    """Once, to somebody who is new here."""
    if live.keep.get("toured") or live.keep.get("recent") or live.keep.get("did") or not live.keep.get("agreed"):
        return
    live.keep["toured"] = True
    live.save()
    live.answer(say("Πρώτη φορά εδώ; Γράψε /ξενάγηση και σου δείχνω πέντε πράγματα στα δικά σου προγράμματα.", "First time here? Write /tour and I show you five things in your own programs."), hold=20)
