"""People correct themselves while they speak: "open Spotify, no wait, open Word". What counts is the last thing they said.
Only words that cannot mean anything else. "Open Spotify, not Word" is no correction, and what somebody dictates is never touched."""
from __future__ import annotations

import re

from rules import plain

STOP = "stop"
# said alone: whatever runs or waits ends at once
HALT = re.compile(r"(?:(?:claude|κλοντ|κλωντ) )?(?:(?:οχι|μη|μην|ωπα|οπα|no|non|nein|nao|ne|wait|stop|attends|warte|espera|aspetta) )*"
                  r"(?:οχι περιμενε|περιμενε οχι|οχι οχι|μη|μην|μη το (?:στειλεισ|κανεισ|πατησεισ|σβησεισ)|μην το (?:στειλεισ|κανεισ|πατησεισ|σβησεισ)|ασ ?το|αστο|ακυρο|ακυρωσε το"
                  r"|wait no|no wait|no no|hold on|don ?t|do not|(?:don ?t|do not) (?:send|do|press|delete)(?: (?:it|that))?|cancel (?:it|that)|never ?mind|forget it|leave it"
                  r"|non attends|attends non|n(?: ?)envoie pas|ne l ?envoie pas|laisse tomber|nein warte|warte nein|nicht (?:senden|schicken)|lass es|vergiss es"
                  r"|no espera|espera no|no lo (?:envies|hagas)|dejalo|no aspetta|aspetta no|non (?:inviarlo|farlo|mandarlo)|lascia (?:stare|perdere)|nao espera|espera nao|nao (?:envies|facas)(?: isso)?|deixa(?: estar)?)")
# between two halves: the first one does not count any more
SURE = (r"οχι περιμενε|περιμενε οχι|οχι οχι|οχι λαθοσ|λαθοσ|συγγνωμη εννοω|εννοω|εννοουσα|η μαλλον|no wait|wait no|no no|i mean|i meant|scratch that|sorry i mean|or rather"
        r"|non attends|attends non|je veux dire|je voulais dire|ou plutot|nein warte|warte nein|ich meine|ich meinte|oder besser|no espera|espera no|quiero decir|mejor dicho|no aspetta|aspetta no|volevo dire|anzi|nao espera|espera nao|quero dizer|ou melhor")
LOOSE = r"actually|sorry|συγγνωμη|βασικα|τελικα|en fait|eigentlich|en realidad|in realta|na verdade"  # count only when a whole new order follows
GONE = re.compile(r"(?:οχι |no |non |nein |nao )?(?:αστο|ασ το|ασ ?το|ακυρο|ξεχνα το|τιποτα|leave it|forget it|never ?mind|cancel(?: that| it)?|laisse(?: tomber)?|lass es|vergiss es|dejalo|olvidalo|lascia (?:stare|perdere)|deixa(?: estar)?|esquece)")
WRITES = re.compile(r"\b(?:γραψε|γραψτε|γραφει|σημειωσε|πεσ (?:του|τησ|τουσ|στον|στην|στη)|μεταφρασ\w*|μηνυμα|μαιλ|email|mail|απαντησ\w*|υπαγορευσ\w*|τραγουδι|write|type|note|tell|say|translate|message|reply|dictate|song|lyrics"
                    r"|ecris|note|dis|traduis|message|schreib\w*|sag|ubersetz\w*|nachricht|escribe|di|dile|traduce|mensaje|scrivi|di|traduci|messaggio|escreve|diz|traduz|mensagem)\b")
VERB = re.compile(r"(?:(?:λοιπον|ok|οκ|και|and|ξερεισ τι) )?(\w+(?: (?:μου|me|mir|moi|mi))?)(?: (?:το|τον|την|τη|τα|τισ|τουσ|the|a|an|le|la|les|l|den|die|das|el|los|las|il|lo|gli|i|o|os|as))?\b")


def split(text: str, words: str) -> tuple[str, str] | None:
    """The two halves around the last correction, in the words of the person."""
    flat, where = "", []
    for i, c in enumerate(text):  # plain() may change the length, so every letter keeps its place
        p = plain(c)
        p = p if p.strip() and re.match(r"\w", p) else " "
        flat += p
        where += [i] * len(p)
    some = [m for m in re.finditer(rf"(?<!\w)(?:{re.sub(r' ', ' +', words)})(?!\w)", flat)]
    if not some:
        return None
    a, b = some[-1].span()
    return text[:where[a]].strip(" ,.;:-–—…"), text[where[b - 1] + 1:].strip(" ,.;:-–—…!")


def flat(text: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", plain(text)).split())


def mend(text: str, known=lambda t: False) -> str:
    """The sentence that counts. known(sentence): this is an order of its own."""
    if not text or "\n" in text or text.lstrip().startswith("/") or re.search(r"[«»“”\"]", text):
        return text
    t = flat(text)
    if HALT.fullmatch(t):
        return STOP
    if len(t.split()) > 22 or WRITES.search(t):
        return text
    for words, loose in ((SURE, False), (LOOSE, True)):
        got = split(text, words)
        if not got or not got[1]:
            continue
        first, rest = got
        if re.search(r"λάθος\s*$|λαθος\s*$", text[:len(text) - len(rest)].rstrip(" ,.;:-–—"), re.I) and not re.search(r"[,.;:–—-]\s*(?:όχι,? )?λ[άα]θος", text, re.I) and not re.match(r"(?:το|τον|την|τη|τα|στο|στη|στην|στον)\b", flat(rest)) and not known(rest):
            continue  # "the file wrong prices"
        if GONE.fullmatch(flat(rest)):
            return STOP
        if known(rest):
            return rest
        if loose or not first:
            continue
        m = VERB.match(plain(first))
        if m and len(rest.split()) <= 6 and len(plain(first)) == len(first):
            head = first[:m.end()] if not re.match(r"(?:το|τον|την|τη|τα|στο|στη|στην|στον|the|to|le|la|den|die|das|el|il|o|a)\b", flat(rest)) else first[:m.end(1)]
            if known(f"{head} {rest}"):
                return f"{head} {rest}"
        return rest if len(rest.split()) > 6 else text
    m = split(text, r"οχι αστο|οχι ασ το|no leave it|no forget it|no never ?mind|non laisse|nein lass es|no dejalo|no lascia stare|nao deixa")
    return STOP if m and m[0] and not m[1] else text
