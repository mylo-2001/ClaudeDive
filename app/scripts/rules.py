"""What a button or a text means, without anything of Windows: the program, the hidden browser and the server use the same rules."""
from __future__ import annotations

import re
import unicodedata

class Stop(Exception):
    """Ends a job with one sentence for the person."""


RISKY = re.compile(
    r"\b(send|submit|publish|post|delete|remove|erase|pay|buy|purchase|order|transfer|confirm|accept|agree|sign|"
    r"install|uninstall|format|reset|discard|don.?t save|"
    r"envoyer|envoie|publier|supprimer|effacer|payer|acheter|commander|accepter|confirmer|senden|absenden|abschicken|loschen|kaufen|bestellen|bezahlen|akzeptieren|zustimmen|bestatigen|veroffentlichen|"
    r"enviar|publicar|eliminar|borrar|pagar|comprar|aceptar|confirmar|invia|inviare|pubblica|elimina|paga|acquista|compra|ordina|accetta|conferma|apagar|excluir|aceitar)\b"
    r"|αποστολ|στειλ|υποβολ|δημοσ|διαγραφ|αφαιρεσ|πληρωμ|πληρωσ|αγορ|παραγγελ|μεταφορ|επιβεβαιωσ|αποδοχ|συμφων|"
    r"υπογραφ|εγκαταστασ|μορφοποιησ|επαναφορ|να μην αποθηκευτ")  # compared with plain(): lower case, no accents
HARD = re.compile(  # of the risky ones, what the person always presses alone, even after a yes
    r"\b(pay|buy|purchase|order|transfer|accept|agree|sign|install|uninstall|format|reset|"
    r"payer|acheter|commander|accepter|kaufen|bestellen|bezahlen|akzeptieren|zustimmen|pagar|comprar|aceptar|paga|acquista|compra|ordina|accetta|aceitar)\b"
    r"|πληρωμ|πληρωσ|αγορ|παραγγελ|μεταφορ|αποδοχ|συμφων|υπογραφ|εγκαταστασ|μορφοποιησ|επαναφορ")
HARD = re.compile(HARD.pattern + r"|\b(?:payments?|paying|purchas\w+|charge|checkout|withdraw\w*|deposit|uberweis\w*|\w*zahlung\w*|bezahl\w*|abheben|paiements?|virement|retirer de l.argent|pagos?|transferir|transferencia|pagament\w+|bonifico|trasferisci|preleva)\b|χρεωσ|εξοφλ|αναληψ|καταθεσ|καταθετ")
RISKY = re.compile(RISKY.pattern + "|" + HARD.pattern + r"|\b(?:reply|forward|trash|wipe|removal|deleting|erasing|versend\w*|verschick\w*|antworten|weiterleit\w*|entfern\w*|verwerf\w*|repondre|transferer|retirer|jeter|responder|reenviar|quitar|descartar|borrar|rispondi|inoltra|rimuov\w*|elimin\w*|scarta|encaminhar|remover|apagar|descartar)\b|σβησ|σβην|καταργ|απαντησ|προωθησ|απορριψ|εκκαθαρ|αφαιρ")
VAGUE = re.compile(r"(ok|yes|continue|next|apply|ναι|οκ|συνεχεια|εφαρμογη|ενταξει)\W*")  # its meaning is in the text around it


def plain(t: str) -> str:
    """Lower case without accents, one letter for one letter, final sigma as sigma."""
    return "".join(unicodedata.normalize("NFD", c)[0].lower() for c in t).replace("ς", "σ")


UNSEEN = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u3164\uffa0\ufe00-\ufe0f\U000e0000-\U000e0fff]")  # letters without a shape, beside the classes Cf and Cc


def even(t: str, gap: str = "") -> str:
    """Without letters that cannot be seen and marks over letters, and with plain spaces and dashes: the rules look at what a person would read. gap: what stands in their place."""
    out = []
    for c in unicodedata.normalize("NFKC", UNSEEN.sub("\u200b", t)):
        k = unicodedata.category(c)
        out.append(" " if k == "Zs" else "-" if k == "Pd" else gap if k in ("Cf", "Cc") and c not in "\n\t" else "" if k in ("Mn", "Me") else c)
    return "".join(out)


def ways(t: str) -> list[str]:
    """All ways to read a label, for the rules that search in it: "Pay|Now" with something unseen between is one word or two, and PayNow is two."""
    return list(dict.fromkeys(plain(x) for x in (even(t), even(t, " "), re.sub(r"(?<=[^\W\d_])(?=[A-ZΑ-Ω][a-zα-ω])", " ", even(t)))))


def read(t: str) -> str:
    return " \n ".join(ways(t))


HUSH = re.compile(r"passw|passcode|passphrase|κωδικ\w*(?! ?(?:\w+ )?(?:παραγγελ|προιοντ|αποστολ|εκπτωσ|κουπον))|συνθηματικ|\bpins?\b|\bcv[vc]2?\b|\b[th]?otp\b|\b2fa\b|secret|credential|(?:api|private|access|recovery|security)[ _-]?(?:key|code)|token|\biban\b"
                  r"|kennwort|geheimzahl|zugangsdaten|sicherheitscode|mots? de passe|code (?:secret|confidentiel|d.acces|de securite)|\bmdp\b|contrasena|clave (?:de|secreta|privada)\b|codigo (?:de )?(?:seguridad|acceso|verificacion|seguranca|acesso|verificacao)"
                  r"|parola (?:d.ordine|chiave)|codice (?:di )?(?:accesso|sicurezza|segreto|verifica)|\bsenhas?\b|palavra[ -]?passe|(?:one.?time|verification) code|kodikos|kwdikos")
KEYLIKE = re.compile(r"(?<![A-Za-z0-9])(?:(?:sk|pk|rk)(?:[-_][A-Za-z0-9]{2,12}){0,3}[-_](?=[A-Za-z_-]{0,60}\d|[A-Za-z]{14})[-_A-Za-z0-9]{12,}|(?:github_pat|glpat|xox[a-z]|SG|GOCSPX|shp[a-z]{2})[-_.][-_.A-Za-z0-9]{12,}|(?:gh[a-z]|npm|hf)_[A-Za-z0-9]{16,})|\b\d{8,12}:AA[\w-]{30,}|/webhooks?/|hooks\.[a-z]+\.com/|\bwebhook[^\s]*[=/]\S{6}|\b(?:AKIA|ASIA|AIza)[A-Za-z0-9_-]{12,}|\beyJ[\w-]{10,200}\.(?:[\w-]{10}|[\w-]{0,9}\.[\w-]{10})|\beyJ[\w-]{200}")  # a key by its own look, without a word beside it


def hush(t: str) -> bool:
    """These words stand beside something secret, also as user_pin, access-token or accessToken."""
    p = plain(t)
    return bool(KEYLIKE.search(t) or HUSH.search(p) or HUSH.search(re.sub(r"[_\-.]+", " ", p)) or HUSH.search(plain(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", t))))


# titles of windows that are never looked at
PRIVATE = re.compile(r"gmail|outlook|inbox|εισερχομενα|\bmail\b|bank|τραπεζ|paypal|stripe|checkout|πληρωμ|payment|messenger|whatsapp|viber|telegram|signal|password|κωδικ|\blog ?in\b|συνδεση|taxis|aade|gov\.gr|incognito|inprivate|ανωνυμ\w* περιηγηση|private browsing|ιδιωτικ\w* περιηγ\w*|messages|μηνυμα|\bsign[ -]?(?:in|on|up)\b|συνδεσ|slack|discord|microsoft teams|skype|revolut|\bwise\b|alpha ?web|e-?banking|winbank|posteingang|nachrichten|anmeld|passwor|kennwort|boite de reception|messagerie|\bconnexion$|^connexion\b|se connecter|mot de passe|correo|bandeja|iniciar sesion|contrasena|accedi|posta in arrivo|messaggi|caixa de entrada|mensagens|\bentrar\b|\bsenha\b|sparkasse|banque|banco|\bbanca\b|navigation privee|privater (?:tab|modus)|navigazione anonima|navegacao priva(?:da|tiva)|privenavigatie|privates fenster|navegacion privada|navigazione in incognito|navegacao anonima|authenticator|one.?time code|\b2fa\b", re.I)
SHUT = re.compile(r"\bbank|τραπεζ|e-?banking|winbank|alpha ?web|paypal|stripe|checkout|πληρωμ|payment|revolut|\bwise\b|password|passwor|κωδικ[οω]\w* προσβ|kennwort|mot de passe|contrasena|\bsenha\b|\blog ?in\b|\bsign[ -]?(?:in|up)\b|συνδεσ|anmeld|se connecter|iniciar sesion|accedi|taxis|aade|incognito|inprivate|"
                  r"ανωνυμ\w* περιηγ|private browsing|ιδιωτικ\w* περιηγ\w*|navigation privee|privater (?:tab|modus)|navigazione anonima|navegacao priva(?:da|tiva)|privenavigatie|privates fenster|navegacion privada|navegacao anonima|sparkasse|banque|banco|\bbanca\b|authenticator|one.?time code|\b2fa\b", re.I)


MODELS = {"haiku": r"haiku|χαικου|huiku|xaikou", "sonnet": r"sonnet|σονετ|σοννετ", "opus": r"opus|οπουσ", "fable": r"fable|φειμπλ|φαμπλ"}  # what people call them, in plain() letters
