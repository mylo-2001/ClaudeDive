"""What people say about music and loudness, the same on Windows, Linux and Mac. Only words are read here."""
import re

LOUD = r"ενταση\w*|entash|entasi|volume|φωνη|ηχο\w*|hxo|ixo"
THE = r"(?: (?:λιγο|πολυ|μου|την?|τον?|thn?|tin?|to|the|up|down))*"
UP = r"δυναμω\w*|dynamos\w*|dinamos\w*|ανεβα[σζ]\w*|aneva[sz]\w*|αυξη\w*|αυξαν\w*|auks\w*|afks\w*|δυνατα|δυνατοτερα|louder|turn (?:it )?up|volume up|raise|increase"
DOWN = r"χαμηλω\w*|xamilo\w*|xamhlv\w*|κατεβα[σζ]\w*|kateva[sz]\w*|μειω\w*|mio[sn]\w*|meiv\w*|σιγα|σιγοτερα|χαμηλοτερα|quieter|turn (?:it )?down|volume down|lower|decrease"
OPEN = rf"(?:ανοι\w*|anoi\w*|open){THE} (?:{LOUD})"  # "open the volume" is how people say louder
SHUT = rf"(?:κλει\w*|klei\w*|μηδενισ\w*|mute){THE} (?:{LOUD})"


SITE = r"youtube|γιουτουμπ\w*|tik ?tok|τικ ?τοκ|insta(?:gram)?|ινστα\w*|facebook|φεισμπουκ|φεησμπουκ|netflix|νετφλιξ|twitch|reels?|stories|βιντεο\w*|videos?|ταινια\w*|σειρασ?|movie|chrome|browser|σελιδα\w*"


def level_words(t: str) -> str | None:
    """'+15', '-15' or '50' from the words about loudness, whatever program they are for."""
    if re.search(r"\b(?:γιατι|ποσ[οηα]|why|how loud)\b", t):
        return None  # a question
    t = re.sub(r"\b(?:μην?|οχι|don.?t|not) (?:(?:την?|τον?|μου|it) )*\w+", " ", t)  # "do not lower it, raise it"
    up, down, loud = re.search(rf"\b(?:{UP}|{OPEN})\b", t), re.search(rf"\b(?:{DOWN})\b", t), re.search(rf"\b(?:{LOUD})\b", t)
    if n := re.search(r"\b(\d{1,3})\b", t):
        return str(min(100, int(n[1]))) if loud or up or down else None
    if up and down:
        return None  # both ways in one sentence: Claude reads it
    if (up or down) and re.search(r"τερμα|μεγιστ|maximum|\bmax\b|οσο παει", t):
        return "100" if up else "0"
    if loud and re.search(r"\b(?:μιση|μισο|μεση|half)\b", t):
        return "50"
    little = re.search(r"\bλιγ\w*|\bbit\b|a little", t)
    return ("+5" if little else "+15") if up else ("-5" if little else "-15") if down else "0" if re.search(rf"\b(?:{SHUT})\b", t) else None


def parse(t: str) -> str | None:
    """The same, when the words are about how loud Spotify (or the music) is."""
    if not re.search(r"spotify|σποτιφα[ιη]|μουσικη|τραγουδι|\bsong\b|\bmusic\b", t) or len(t.split()) > 14 or re.match(r"(παιξε|play)\b", t):
        return None
    if re.search(rf"\b(?:{SITE})\b", t) and not re.search(r"spotify|σποτιφα[ιη]", t):
        return None  # "upload the song to TikTok"
    return level_words(t)


COMPUTER = r"(?: (?:στον?|του|τον|on|of|the|my|μου|ολου|ολο))* (?:υπολογιστη?|pc|computer|laptop|λαπτοπ)"
SOFT = r"(?:μπορεισ να |θελω να |σε παρακαλω |please |can you |λιγο |και )*"
TAIL = r"(?: (?:λιγο|πολυ|ακομα|κι|και|αλλο|παλι|τερμα|στο|μεχρι|\d{1,3}|τοισ|εκατο|%|more|again|a|bit|to|please|ρε|σε παρακαλω|και αλλο))*"


def parse_plain(t: str) -> str | None:
    """"Raise the volume", with no program named, or the computer: the whole sentence must be only that."""
    bare = r"δυναμω\w*|χαμηλω\w*|πιο (?:δυνατα|σιγα)|louder|quieter|turn it (?:up|down)|volume (?:up|down)"
    if re.fullmatch(rf"{SOFT}(?:(?:{UP}|{DOWN}){THE} (?:{LOUD})|{OPEN}|{SHUT}|{bare}){THE}(?:{COMPUTER})?{TAIL}\W*", t):
        return level_words(t)
    return None


THING = r"(?:tragoud\w*|mousik\w*|spotify|σποτιφα[ιη]|τραγουδι\w*|μουσικη\w*|κομματι|songs?|music|track)"


def parse_track(t: str) -> str | None:
    """'next' or 'previous' when they want another song and do not say which one."""
    end = rf"(?: (?:στο|απο το|του|on|in|παρακαλω|please|το|τη|the|{THING}))*\W*"
    if re.fullmatch(rf"{SOFT}(?:(?:βαλ\w*|παιξ\w*|πηγαιν\w*|πα\w*|δωσ\w*|go|play|put)(?: (?:στο|το|μου|to|the|on))* )?(?:επομενο|αλλο|next|another) {THING}{end}", t) \
            or re.fullmatch(rf"{SOFT}(?:αλλαξ\w*|αλλαζ\w*|alla[kxzg]\w*|αλλαγη|προσπερασ\w*|change|skip)(?: (?:το|τη|μου|the|this))* {THING}{end}", t) or re.fullmatch(rf"{SOFT}(?:επομενο|next){end}", t) \
            or len(t.split()) < 13 and re.search(r"\bαλλα[ξζ]\w* .*\bτραγουδι\b", t) and re.search(r"\b(?:βαλ\w*|παιξ\w*) (?:μου )?το επομενο\W*$", t):
        return "next"
    if re.fullmatch(rf"{SOFT}(?:(?:βαλ\w*|παιξ\w*|πηγαιν\w*|πα\w*|γυρν\w*|γυρισ\w*|go|play|put)(?: (?:στο|το|μου|to|the|on|back))* )?(?:προηγουμενο|previous){end}", t):
        return "previous"
    return None
