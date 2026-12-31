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
BOOKS = (r"\b(?:complete|confirm|finish|finali[sz]e|make) (?:my |your |the )?(?:booking|reservation)\b|\bbook (?:and|&) pay\b|(?:ολοκληρωση|επιβεβαιωση|οριστικοποιηση) (?:τησ )?κρατησησ|buchung (?:abschlie(?:ss|ß)en|bestatigen)"
         r"|(?:finaliser|confirmer) (?:la |ma )?reservation|(?:finalizar|confirmar|concluir|completar) (?:la |a |mi |minha )?reserva\b|(?:completa|conferma) (?:la )?prenotazione")  # the last button of a hotel or an airline
BOOKS += (r"|\b(?:valide[rz]?|passe[rz]?|finalise[rz]?|termine[rz]?|confirme[rz]?|regle[rz]?|je) (?:\w+ )?commande\b|\bregler\b|\bvalider (?:mon|le) panier\b|\bvalider et payer\b"
          r"|\b(?:realizar|tramitar|hacer|finalizar|terminar|confirmar|enviar|fazer|fechar|concluir|completar) (?:\w+ )?(?:pedido|encomenda|compra|reserva)\b|\bpedir (?:ahora|agora)\b|\bencomendar\b"
          r"|\b(?:effettua|invia|concludi|completa|conferma|procedi a\w*) ?(?:\w+ )?(?:l.)?(?:ordine|acquisto|prenotazione)\b|\b(?:bestellung|auftrag|buchung) (?:aufgeben|abschicken|abschlie(?:ss|ß)en|absenden|erteilen|bestatigen)\b"
          r"|\breorder\b|\b(?:rent|lease|hire|enroll|order|book|reserve) now\b|\b(?:swipe|slide) to \w+|\badd card and\b|κλεισ(?:ε|τε) (?:(?:το|την|τα|τισ) )?(?:εισιτηρι|θεσ|δωματι|κρατησ)|(?:στειλ|καν|ολοκληρωσ)\w* (?:την )?(?:παραγγελια|αγορα|κρατηση)")
HARD = re.compile(HARD.pattern + "|" + BOOKS)
RISKY = re.compile(RISKY.pattern + "|" + BOOKS + r"|\b(?:book|reserve|book now|reserver|buchen|reservar|prenota)\b|\bκρατηση\b|κανε κρατηση|κλειστε (?:τωρα|δωματ|εισιτ)")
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


def seen(t: str) -> str:
    """A text without the letters that nobody sees, so that a question shows all that is written."""
    return UNSEEN.sub("", "".join(c for c in t if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf")))


def line(t: str, most: int = 200) -> str:
    """A name from a page as one line, so that it cannot add lines of its own to a question."""
    t = " ".join(even(str(t)).split())
    return t if len(t) <= most else t[:most] + "…"


def ways(t: str) -> list[str]:
    """All ways to read a label, for the rules that search in it: "Pay|Now" with something unseen between is one word or two, and PayNow is two."""
    return list(dict.fromkeys(plain(x) for x in (even(t), even(t, " "), re.sub(r"(?<=[^\W\d_])(?=[A-ZΑ-Ω][a-zα-ω])", " ", even(t)))))


def read(t: str) -> str:
    return " \n ".join(ways(t))


HUSH = re.compile(r"passw|passcode|passphrase|(?<!ταχυδρομικοσ )(?<!ταχυδρομικο )(?<!ταχυδρομικου )(?<!ταχ\. )(?<!ταχ\.)(?<!ταχ )(?<!ταχ  )(?<!ταχυδρ\. )κωδικ\w*(?! ?(?:\w+ )?(?:παραγγελ|προιοντ|αποστολ|εκπτωσ|κουπον|χωρασ|πολησ|περιοχησ))|συνθηματικ|\bpins?\b|\bcv[vc]2?\b|\b[th]?otp\b|\b2fa\b|secret|credential|(?:api|private|access|recovery|security)[ _-]?(?:key|code)|token|\biban\b"
                  r"|kennwort|geheimzahl|zugangsdaten|sicherheitscode|mots? de passe|code (?:secret|confidentiel|d.acces|de securite)|\bmdp\b|contrasena|clave (?:de|secreta|privada)\b|codigo (?:de )?(?:seguridad|acceso|verificacion|seguranca|acesso|verificacao)"
                  r"|parola (?:d.ordine|chiave)|codice (?:di )?(?:accesso|sicurezza|segreto|verifica)|\bsenhas?\b|palavra[ -]?passe|(?:one.?time|verification) code|kodikos|kwdikos")
KEYLIKE = re.compile(r"(?<![A-Za-z0-9])(?:(?:sk|pk|rk)(?:[-_][A-Za-z0-9]{2,12}){0,3}[-_](?=[A-Za-z_-]{0,60}\d|[A-Za-z]{14})[-_A-Za-z0-9]{12,}|(?:github_pat|glpat|xox[a-z]|SG|GOCSPX|shp[a-z]{2})[-_.][-_.A-Za-z0-9]{12,}|(?:gh[a-z]|npm|hf)_[A-Za-z0-9]{16,})|\b\d{8,12}:AA[\w-]{30,}|/webhooks?/|hooks\.[a-z]+\.com/|\bwebhook[^\s]*[=/]\S{6}|\b(?:AKIA|ASIA|AIza)[A-Za-z0-9_-]{12,}|\beyJ[\w-]{10,200}\.(?:[\w-]{10}|[\w-]{0,9}\.[\w-]{10})|\beyJ[\w-]{200}")  # a key by its own look, without a word beside it


CARDS = re.compile(r"[2-6]|8[12]|9792")
DIGITS, ACCOUNT = re.compile(r"\d(?:[ .\-/]{0,2}\d){12,}"), re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}")


def card(t: str) -> bool:
    """The number of a card, by its own check digit, also with other digits around it, or of a bank account."""
    for m in DIGITS.finditer(t):
        parts = re.findall(r"\d+", m[0])
        whole = "".join(parts)
        if len(whole) < 20 and len(set(whole)) > 1 and checked(whole):  # alone it may begin with any digit
            return True
        for i, part in enumerate(parts):
            line = "".join(parts[i:i + 20])
            for at in range(len(part)) if len(part) > 12 else sorted({0, max(0, len(part) - 4), max(0, len(part) - 6)}):  # cards are written in groups of four, or four and six
                x = line[at:at + 19]
                if CARDS.match(x) and any(checked(x[:n]) for n in range(13, len(x) + 1)):
                    return True
    return bool(ACCOUNT.search(t))


def checked(n: str) -> bool:
    d = [int(c) for c in reversed(n)]
    return (sum(d[::2]) + sum(sum(divmod(2 * x, 10)) for x in d[1::2])) % 10 == 0


def hush(t: str) -> bool:
    """These words stand beside something secret, also as user_pin, access-token or accessToken."""
    p = plain(t)
    return card(t) or bool(KEYLIKE.search(t) or HUSH.search(p) or HUSH.search(re.sub(r"[_\-.]+", " ", p)) or HUSH.search(plain(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", t))))


def leaks(t: str) -> bool:
    """A longer text: is there a secret in one of its sentences? An article about passwords holds none, "the password is hunter2" does."""
    if card(t) or KEYLIKE.search(t):
        return True
    parts = [x.strip() for x in re.split(r"[\n!?;]+|\.\s", t) if x.strip()]
    for x, after in zip(parts, [*parts[1:], ""]):
        if hush(x) and (len(t) < 200 or re.search(r"\d|[:=]\s*\S", x) or re.search(r"\b(?:is|was|ειναι|ηταν|einai|itan|ist|lautet|est|es|sera|e)\s+[^\w\s]*\S+$", plain(x))
                        or len(x.split()) < 6 and len(after.split()) in (1, 2)):  # a label, and what belongs to it on the next line
            return True
    return False


# titles of windows that are never looked at
PRIVATE = re.compile(r"gmail|outlook|inbox|εισερχομενα|\bmail\b|bank|τραπεζ|paypal|stripe|checkout|πληρωμ|payment|messenger|whatsapp|viber|telegram|signal|password|κωδικ|\blog ?in\b|συνδεση|taxis|aade|gov\.gr|incognito|inprivate|ανωνυμ\w* περιηγηση|private browsing|ιδιωτικ\w* περιηγ\w*|messages|μηνυμα|\bsign[ -]?(?:in|on|up)\b|συνδεσ|slack|discord|microsoft teams|skype|revolut|\bwise\b|alpha ?web|e-?banking|winbank|posteingang|nachrichten|anmeld|passwor|kennwort|boite de reception|messagerie|\bconnexion$|^connexion\b|se connecter|mot de passe|correo|bandeja|iniciar sesion|contrasena|accedi|posta in arrivo|messaggi|caixa de entrada|mensagens|\bentrar\b|\bsenha\b|sparkasse|banque|banco|\bbanca\b|navigation privee|privater (?:tab|modus)|navigazione anonima|navegacao priva(?:da|tiva)|privenavigatie|privates fenster|navegacion privada|navigazione in incognito|navegacao anonima|authenticator|one.?time code|\b2fa\b", re.I)
SHUT = re.compile(r"\bbank|τραπεζ|e-?banking|winbank|alpha ?web|paypal|stripe|checkout|πληρωμ|payment|revolut|\bwise\b|password|passwor|κωδικ[οω]\w* προσβ|kennwort|mot de passe|contrasena|\bsenha\b|\blog ?in\b|\bsign[ -]?(?:in|up)\b|συνδεσ|anmeld|se connecter|iniciar sesion|accedi|taxis|aade|incognito|inprivate|"
                  r"ανωνυμ\w* περιηγ|private browsing|ιδιωτικ\w* περιηγ\w*|navigation privee|privater (?:tab|modus)|navigazione anonima|navegacao priva(?:da|tiva)|privenavigatie|privates fenster|navegacion privada|navegacao anonima|sparkasse|banque|banco|\bbanca\b|authenticator|one.?time code|\b2fa\b", re.I)


NEVER = re.compile(r"incognito|inprivate|ανωνυμ\w* περιηγ|private browsing|ιδιωτικ\w* περιηγ|navigation privee|privater (?:tab|modus)|navigazione anonima|navegacao priva|privenavigatie|privates fenster|navegacion privada|navegacao anonima|authenticator|one.?time code|\b2fa\b", re.I)
FIELDS = re.compile(r"passw|\bpwd\b|current-password|new-password|one.?time|(?:security|verification|access|recovery) code|\b(?:otp|pin|cvc|cvv|iban|ssn|afm|amka)\b|\bcc-|card.?(?:num|no\b|holder)|account.?num|tax.?id|passport|(?<!ταχυδρομικοσ )(?<!ταχυδρομικο )(?<!ταχυδρομικου )(?<!ταχ\. )(?<!ταχ\.)(?<!ταχ )(?<!ταχ  )(?<!ταχυδρ\. )κωδικ\w*(?! ?(?:\w+ )?(?:παραγγελ|προιοντ|αποστολ|εκπτωσ|κουπον|χωρασ|πολησ|περιοχησ))|αριθμ\w* (?:καρτ|λογαρ)|\b(?:αφμ|αμκα|πιν)\b|kennwort|mot de passe|contrasena|\bsenha\b|kartennummer|numero (?:de )?(?:carte|tarjeta|cartao|carta)", re.I)  # on a web page the person fills these


# paying with a card that the shop has saved: the button, the wish and the amount. Sending money to people stays with the person
PAYS = re.compile(r"\b(?:pay|buy|purchase|order|checkout|payer|acheter|commander|kaufen|bestellen|bezahlen|pagar|comprar|pedir|paga|acquista|compra|ordina)\b|πληρωμ|πληρωσ|αγορ[αα]|παραγγελ" + "|" + BOOKS)
NOT_PAYS = re.compile(r"\b(?:transfer\w*|withdraw\w*|deposit|sell|trade|bid|bet|donat\w*|subscri\w*|trial|install\w*|uninstall|agree|accept|sign|delete|remove|card|orders|history|uberweis\w*|virement|transferi\w*|bonifico|preleva|abonn\w*|suscri\w*|abbona\w*|assin\w*)\b|μεταφορ|εμβασμ|αναληψ|καταθεσ|πωλησ|στοιχημ|συνδρομ|δοκιμ|διαγραφ|ακυρ|καρτ|ιστορικ")
WANTS_PAY = re.compile(
    r"\b(?:pay|buy|purchase|checkout|check out|payer|acheter|commander|commande[- ](?:moi|le|la|les)|kauf\w*|bestell\w*|bezahl\w*|pagar|paga|comprar|compra(?:me|melo|mela|lo|la|los|las)?|acquista\w*|ordina(?:mi|melo|lo|la|li|le)|encomenda\w*"
    r"|(?:place|make|complete|finish) (?:the |an |my )?order|order (?:me|us|it|one|this|that|these|those|some)(?! (?:\w+ ){0,2}(?:by|from (?:new|old|a to))\b)|(?:order|book) (?:\w+ ){0,4}(?:tickets?|rooms?|tables?|flights?|hotels?|pizzas?|food|taxi|trips?|trains?|stay)"
    r"|agoras\w*|parag+[ei]+l[ae]\w*|parig+[ei]+l\w*|pl[hi]r[ow]s\w*)\b|πληρωσ|πληρωνε|αγορασ|παραγγειλ|παρηγγειλ|κλεισε (?:\w+ ){0,3}(?:εισιτηρ|δωματ|ξενοδοχ|πτησ|ταξιδ|τραπεζι\b|διαμον)|(?:κανε|κανεισ|καντε) (?:\w+ ){0,2}κρατηση|κρατησε (?:\w+ ){0,2}(?:δωματ|τραπεζ)|\b(?:kane|kaneis) (?:\w+ ){0,2}kratisi|\bkl[ei]+se (?:\w+ ){0,3}(?:eisit|isit|domat|dvmat|ksenod|xenod|ptis|taksid|taxid)|\b(?:make|complete) (?:the |a |my )?(?:booking|reservation)\b")
NO_PAY = re.compile(r"\b(?:don.?t|do not|never|without|not to|before you|μην?|χωρισ(?: να)?|min|mhn|xoris|xwris|nicht|ohne|kein\w*|sans|ne|non|senza|no|sin|nao|sem)\W+(?:\w+\W+){0,3}$")


def wants_pay(said: str) -> bool:
    """The person asks for something to be bought. "Do not buy it" and "order the files by date" are no such wish."""
    t = plain(said)
    return any(not NO_PAY.search(t[max(0, m.start() - 40):m.start()]) and not re.search(r"\b(?:lista|liste) d\w+ (?:la )?$", t[:m.start()]) for m in WANTS_PAY.finditer(t))
COIN = (r"€|\$|£|¥|₺|₹|₽|₴|₩|฿|₫|₦|₱|₪|₡|₲|₵|₭|₮|(?<![^\W\d_])(?:eur|euros?|usd|gbp|chf|pln|zl|zł|sek|nok|dkk|kr|czk|kc|kč|huf|ron|lei|bgn|rsd|tl|cad|aud|nzd|jpy|inr|brl|mxn|ils|aed|sgd|hkd|cny|rmb|krw|zar|thb|uah|egp|sar|qar|kwd|myr|idr|vnd|clp|ars)(?![^\W\d_])\.?|ευρω|лв")
AMOUNT = re.compile(rf"(?:{COIN})\s?\d[\d.,]{{0,24}}|\d[\d.,]{{0,24}}\s?(?:{COIN})", re.I)
SPARED = re.compile(r"saving|you save|discount|ersparnis|gespart|rabatt|economi|remise|ahorr|descuento|risparmi|sconto|poupan|desconto|εξοικονομ|κερδιζ|εκπτωσ")
TOTAL = re.compile(r"\b(?:(?:sub|grand)?total|to pay|you(?:.ll| will)? pay|(?:be|is|are) charged|zu zahlen|du zahlst|sie zahlen|vous payez|pagas|paghi|θα χρεωθ\w*|θα πληρωσ\w*|πληρωνεισ|amount due|gesamt\w*|summe|montant|importe|totale|a pagar)\b|συνολο|πληρωτε|τελικο ποσο")


def pays(name: str) -> bool:
    t = read(name)
    return bool(PAYS.search(t)) and not NOT_PAYS.search(t)


TO_PAY = re.compile(
    r"(?:(?:continue|proceed|go|move|go on|next)(?: on)?:? (?:to )?(?:the |your |secure )*(?:payment|checkout)|(?:secure )?check ?out"
    r"|(?:συνεχεια|μεταβαση|προχωρησ\w*|συνεχισ\w*|πηγαινε|επομενο)(?: (?:στην?|στο|προσ|για|σε|την?|το))* ?:? ?(?:πληρωμη|ταμειο|ολοκληρωση|παραγγελια)|(?:προσ )?ταμειο"
    r"|(?:weiter |jetzt )?zur (?:kasse|zahlung)(?: gehen)?|(?:passer|continuer|aller|proceder)(?: (?:au|vers le|a la|a))? (?:paiement|caisse)"
    r"|(?:ir|continuar|proceder|pasar|avancar)(?: (?:al|a la|a|ao|para o|para))? (?:pago|caja|pagamento|checkout)|(?:vai|procedi|continua|prosegui)(?: (?:al|alla))? (?:pagamento|cassa|checkout))\W*")


def to_pay(name: str) -> bool:
    """A button that only leads to the page where one pays. It needs a yes too, but it is not the payment."""
    return bool(TO_PAY.fullmatch(" ".join(plain(even(name)).split()).strip(" >→»›")))


SAVED = re.compile(r"(?:καρτα|card|karte|carte|tarjeta|carta|cartao)\w*(?: \w+)? (?:που ληγει|ending|endet|finissant|terminada|che termina|com final)|(?<![•*·●])(?:[•*·●]{2,8}\s?){1,4}\d{4}\b|αποθηκευμεν\w* καρτ|saved card|gespeicherte karte|carte enregistree|\b(?:visa|master ?card|maestro|amex|american express|discover|diners|jcb|unionpay)\b.{0,24}\d{4}\b|\bpaypal\b.{0,12}(?:account|balance|λογαριασμ|konto|compte|cuenta|conto|conta)|\b(?:default|your|saved|selected) payment method|τροποσ πληρωμησ|zahlungsmethode|moyen de paiement|metodo (?:de pago|di pagamento|de pagamento)")


# buttons of a web page that cost something or bind the person, beside the words above
GIVES = re.compile(r"\bdonat\w*|\bpledge\b|\btip (?:now|the|us|[^\w\s]?\d)|\bback (?:this|the|our) (?:project|campaign)|\bcontribute (?:now|to (?:us|this|the|our)|[^\w\s]?\d)|\bsupport (?:us|this (?:project|campaign)|our)\b|\bgive (?:now|today|monthly|[^\w\s]?\d)|στηριξ(?:ε|τε)|\bδωρισ(?:ε|τε)|ενισχυσ(?:ε|τε)|\b(?:send money|top.?up|add (?:funds|money|credit)|(?:place|make|raise|increase) (?:a |my |your |the )?bid|bid (?:now|\d)|authori[sz]e|(?:1|one).click|(?:start|begin|activate|get) (?:my |your |a |the )?(?:\w+ ){0,2}(?:membership|subscription)"
                   r"|jetzt spenden|spenden|geld senden|gebot abgeben|autorisieren|faire un don|je donne|envoyer de l.argent|encherir|autoriser|donar|enviar dinero|pujar|autorizar|dona ora|fai una donazione|invia denaro|autorizza|doar|enviar dinheiro)\b|\bδωρεα\b|\bδωρεεσ\b|(?:στειλε|αποστολη) χρηματ|(?:κανε|υποβολη) προσφορα|εξουσιοδοτ")
PERIOD = r"\b(?:monthly|yearly|annual(?:ly)?)\b|\bper (?:month|year|week)\b|/ ?(?:mo|month|yr|year|week|monat|jahr|mois|an|mes|ano|mese|anno|μηνα|ετοσ|χρονο)\b|\bτον (?:μηνα|χρονο)\b|\b(?:pro|im) (?:monat|jahr)\b|\bpar (?:mois|an)\b|\b(?:al|por) (?:mes|ano)\b|\bal (?:mese|anno)\b"
JOINS = re.compile(PERIOD + r"|\bpremium\b|\bprime\b|\bbecome (?:a |an )?(?:member|patron|supporter|subscriber)|\bswitch to (?:pro|plus)\b|\bsubscri\w*|\bmembership\b|\b(?:free )?trial\b|\bupgrade\b|\brenew(?:al|s|ing)?\b|\b(?:get|claim|grab) (?:it|this|yours|the (?:deal|offer|plan)|plan|\w+ plan)(?: now)?\b|\bjoin (?:now|today|us|premium|pro|plus)\b|\bgo (?:premium|pro|plus)\b|\babonn\w*|\bs.abonner\b|\bessai\b|\bprobemonat\b|\bkostenlos testen\b|\bverlanger\w*|\bmitglied werden\b"
                   r"|\brenouvel\w*|\bsuscri\w*|\brenovar\b|\bprueba\b|\babbona\w*|\brinnova\b|\bprova gratuita\b|\bassinar\b|\bassinatura\b|συνδρομ|\bεγγραφ(?:η|ησ|ειτε|ητε)\b|\bεγγραψου\b|δοκιμαστικ|δωρεαν δοκιμ|αναβαθμισ|ανανεωσ|γινε μελοσ")
ORDER = re.compile(r"\b(?:commandes?|pedido|ordine|encomenda|bestellung|auftrag|order|panier et payer)\b|παραγγελ")  # the thing itself, in a word beside others
LOGS = re.compile(r"(?m:^\s*(?:complete|finish|finalizar|tip|finaliser|fertigstellen|completa|concluir|τελοσ|ολοκληρωση)\s*$)|\b(?:klarna|afterpay|clearpay)\b|\b(?:rent|lease|bid|hire|enroll|sponsor|promote|boost)\b|\b(?:activate|start|choose|select) (?:\w+ )?plan\b|\blog ?in\b|\bcontinue with (?:google|apple|facebook|microsoft)\b|συνδεση|συνδεσου|\beinloggen\b|\banmelden\b|\bse connecter\b|\biniciar sesion\b|\baccedi\b|\biniciar sessao\b")
HARMLESS = re.compile(r"(?:add|back|cancel|close|dismiss|search|menu|show|hide|view|see|details?|more|less|edit|change|apply|coupon|voucher|filter|sort|sizes?|colou?rs?|quantity|qty|increase|decrease|plus|minus|help|continue shopping|keep shopping|skip|no thanks|no|reject|decline|refuse|select|choose|pick|previous|next (?:image|photo|picture|slide|page)|επομενη (?:σελιδα|φωτογραφια|εικονα)|zoom|share|save for later|wishlist|language|copy|print|expand|collapse|open|reload|refresh|home|cart|basket"
                      r"|προσθ\w*|πισω|ακυρ\w*|κλεισ\w*|αναζητ\w*|μενου|εμφανισ\w*|δειτε|δεσ|προβολ\w*|λεπτομερει\w*|περισσοτερ\w*|λιγοτερ\w*|επεξεργ\w*|αλλαγ\w*|εφαρμογη|κουπονι|φιλτρ\w*|ταξινομ\w*|μεγεθ\w*|χρωμα\w*|ποσοτητ\w*|αυξησ\w*|μειωσ\w*|βοηθεια|συνεχεια αγορων|συνεχιστε τισ αγορεσ|παραλειψη|οχι|απορριψ\w*|επιλογ\w*|επιλεξτε|επιλεξε|προηγουμεν\w*|αγαπημεν\w*|αρχικη|καλαθι"
                      r"|hinzufugen|in den warenkorb|zuruck|abbrechen|schlie(?:ss|ß)en|suchen?|anzeigen|andern|bearbeiten|ablehnen|ajouter|retour|annuler|fermer|rechercher|voir|modifier|refuser|anadir|agregar|volver|cerrar|buscar|ver|editar|rechazar|aggiungi|indietro|annulla|chiudi|cerca|vedi|modifica|rifiuta|adicionar|voltar|fechar|pesquisar|recusar)\b.*"
                      r"|(?:(?:eu|us|uk) ?)?\d{1,3}(?:[.,]5)?|(?:x{0,4}[sl]|m|one size)|[-+−–×x<>‹›…]", re.S)
GOES = re.compile(r"\b(?:continue|next|confirm|complete|submit|proceed|finish|weiter|bestatigen|continuer|valider|continuar|siguiente|confirmar|continua|avanti|conferma|seguinte|avancar)\b|συνεχ|επομεν|ολοκληρ|υποβολ|επιβεβ")


PLACE = r"(?:address|shipping|delivery|details|cart|basket|adresse|lieferadresse|lieferung|versand|warenkorb|livraison|panier|direccion|envio|carrito|indirizzo|spedizione|carrello|endereco|entrega|carrinho|διευθυνση|παραδοση|αποστολη|στοιχεια|καλαθι)"
STEP = re.compile(rf"(?:(?:continue|proceed|go|next|back|return|weiter|zuruck|continuer|suivant|retour|continuar|siguiente|volver|continua|avanti|indietro|seguinte|voltar|συνεχεια|συνεχιστε|επομενο|πισω|επιστροφη)[ :]*)(?:(?:to|zur?|zum|a|au|vers|per|para|στην?|στα|στο|προσ) )?(?:(?:the|your|my|la|le|el|il|lo|o|tu|su|den|die|das) |l.)?{PLACE}(?: (?:address|details|options|method|αποστολησ|παραδοσησ))?")  # only words of the way: nothing here finishes an order


def mask(t: str, kind: str = "text") -> str:
    """The words for Claude. Buttons may be called "Change password"; everything else beside such a word is hidden."""
    t = " ".join(even(t).split())
    return "(hidden)" if card(t) or KEYLIKE.search(t) or hush(t) and (kind not in ("button", "menu") or re.search(r"\d|[:=]", t)) else t


def near_card(name: str, link: bool, texts: list[str]) -> bool:
    """A button with words of its own ("Unlock", "Start now") on a page that shows a price and a card already saved: one press could be enough."""
    some = glue(texts)
    return any(SAVED.search(plain(t)) for t in spans(texts)) and any(figures(t) for t in some) and leads(name, link, True)


def onward(name: str) -> bool:
    """It goes to the address, the delivery or the basket and says so, with no other word."""
    return bool(STEP.fullmatch(" ".join(plain(even(name)).strip(" .…→›»>").split())))


def spans(texts: list[str]) -> list[str]:
    """The texts of a page, and neighbours read together: "Visa", "ending in", "4242"."""
    some = glue([t[i:i + 2000] for t in map(str, texts) for i in range(0, max(1, len(t)), 1800)])  # a long text in parts that overlap, so that nothing is left out
    short = [t if len(t) <= 40 else "" for t in some]
    return some + [" ".join(short[i:i + n]) for n in (2, 3, 4) for i in range(len(short) - n + 1) if all(short[i:i + n])]


def carded(texts: list[str]) -> bool:
    """A saved card or another way to pay stands on the page."""
    return any(SAVED.search(p) or HOW.search(p) for p in map(plain, spans(texts)))


OPTION = re.compile(r"""(?:standard|express|economy|premium delivery|pick|up|pickup|courier|couriers|locker|lockers|box|now|acs|elta|speedex|dhl|ups|fedex|dpd|gls|geniki|taxydromiki|store|gift|invoice|receipt|card|cards|credit|debit|paypal|visa|mastercard|maestro|amex|klarna|bank|transfer|cash|cod
    |delivery|shipping|address|home|work|office|free|ending|in|ends|with|from|to|the|your|my|a|an|at|by|on|or|and|for|of|days?|business|working|hours?|weeks?|today|tomorrow|same|next|day|expires?|saved|default|new|other|different|size|small|medium|large|colou?r
    |versand|abholung|rechnung|karte|kreditkarte|lieferung|adresse|zuhause|filiale|kostenlos|tage?|werktage|bis|und|die|der|das|mit|nachnahme|retrait|colis|magasin|livraison|carte|bancaire|facture|gratuite?|jours?|ouvres|domicile|en|a|au|et|recogida|tienda|envio|tarjeta|factura|gratis|dias?|laborables|domicilio|ritiro|negozio|spedizione|carta|fattura|gratuita|giorni|lavorativi|consegna|levantamento|loja|cartao|fatura|uteis|entrega|casa
    |παραλαβη|παραδοση|αποστολη|κουριερ|καταστημα|αποδειξη|τιμολογιο|καρτα|κάρτα|πιστωτικη|χρεωστικη|δωρο|δωρεαν|σπιτι|γραφειο|διευθυνση|αντικαταβολη|μετρητα|τραπεζικη|καταθεση|ημερα|ημερεσ|εργασιμεσ|ωρεσ|σημερα|αυριο|σε|απο|με|το|τη|την|στο|στη|στην|τον|και|για|μου|σου|που|ληγει|εωσ|ωσ|η|ο)""", re.X)


def picks(name: str) -> bool:
    """What a page calls a choice (a circle, a box, a tab) and what also reads like one. The page gives the kind, so the name has to agree."""
    t = read(name)
    if not plainly(name):
        return False
    words_ = re.findall(r"[^\W\d_]+", AMOUNT.sub(" ", plain(even(name))))
    return idle(name) or bool(words_) and all(OPTION.fullmatch(w) for w in words_)  # one word that is not known, and it is asked like any other button


def costs(name: str, link: bool | None, money: bool) -> str:
    """What a button or link of a web page asks for beside its own words: "hard" only the person presses it, "ask" a yes first, "" nothing.
    link: None for a text or a picture, which some pages use as buttons. money: the page shows amounts, or the job is to buy something."""
    t = read(name[:2000])
    if link is None and len(name) > 60:  # a piece of text; pages also use one as a button
        return "ask" if GIVES.search(t) or JOINS.search(t) or pays(name[:2000]) else ""
    if GIVES.search(t):
        return "ask" if link else "hard"
    if JOINS.search(t):
        return "hard" if money and not link else "ask"
    return "ask" if LOGS.search(t) or link is False and AMOUNT.search(t) and not idle(name) else ""


BASKET = re.compile(r"\b(?:(?:add|put|in|into) (?:\w+ ){0,3}(?:cart|basket|bag)|(?:in den|zum) warenkorb|(?:ajouter )?au panier|al carrito|al carrello|(?:ao|no) carrinho)\b|(?:στο|στα) καλαθι")
COLOUR = re.compile(r"(?:(?:light|dark|navy) )?(?:black|white|gr[ea]y|red|blue|green|yellow|orange|pink|purple|brown|beige)|(?:μαυρ|ασπρ|λευκ|γκρι|κοκκιν|μπλε|πρασιν|κιτριν|πορτοκαλι|ροζ|μωβ|καφε|μπεζ)\w*|schwarz|wei(?:ss|ß)|grau|rot|blau|grun|gelb|noir|blanc|gris|rouge|bleu|vert|jaune|negro|blanco|rojo|azul|verde|nero|bianco|rosso|blu|preto|branco|vermelho")


def idle(name: str) -> bool:
    """A button of a shop that neither pays nor goes on to the payment, like a size, a filter or "Back"."""
    p = " ".join(AMOUNT.sub(" ", plain(even(name))).split())
    if BASKET.search(p) and not FINAL.search(p) and not GOES.search(p) and not pays(name) and not HARD.search(p) and not ORDER.search(p):
        return True
    return bool(HARMLESS.fullmatch(p) or COLOUR.fullmatch(p)) and not JOINS.search(p) and not GIVES.search(p) and not re.search(r"\bplan\b|\bπλανο\b", p) and (not GOES.search(p) or bool(re.match(r"(?:continue|keep) shopping|next (?:image|photo|picture|slide|page of results|page)|επομενη (?:σελιδα|φωτογραφια|εικονα)|συνεχεια αγορων|συνεχιστε τισ αγορεσ", p)))


def leads(name: str, link: bool, there: bool) -> bool:
    """A button that leads to a payment or may be the payment itself, although it does not say so: "Checkout", and where a card is saved also "Continue". there: this is the page where the money leaves."""
    if to_pay(name):
        return True
    t = read(name)
    if not there or pays(name) or HARD.search(t) or NOT_PAYS.search(t) and RISKY.search(t) and not GOES.search(t):
        return False  # these have a question of their own, or none may be pressed
    return not idle(name) and (not link or loud(name))


def loud(name: str) -> bool:
    """Its words go on or speak of an order."""
    t = read(name)
    return bool(GOES.search(t) or ORDER.search(t)) or to_pay(name) or pays(name)


FINAL = re.compile(r"\b(?:finali[sz]\w*|finaliza\w*|terminar|termina|terminer|settle|concludi|concluir|proceder|procede[rz]?|purchase|achat|acquisto|absenden|abschicken|fertig|go|send|unlock)\b|κατοχυρωσ|\babschlie|προχωρ|τελοσ|αποστολη παραγγ")
KNOWN = re.compile(r"""(?:add|back|cancel|close|dismiss|search|menu|show|hide|view|see|details?|more|less|edit|change|apply|coupon|voucher|promo|code|filters?|sort|sizes?|colou?rs?|quantity|qty|increase|decrease|plus|minus|help|skip|no|thanks|thank|you|reject|decline|refuse|select|choose|pick|previous|page|image|photo|picture|zoom|share|save|later|wishlist|language|copy|print|expand|collapse|reload|refresh|item|items|product|products|results|reviews?|price|low|high|remove|bag|all|this|that|guide|contact|faq|returns?|policy|privacy|terms|download|load|description|specifications?|compare|play|video|gb|tb|mb|ml|cl|cm|mm|kg|inch|brand|wide|narrow|fit|regular|slim|men|women|kids|unisex
    |προσθηκη|προσθεσε|προσθεστε|πισω|ακυρο|ακυρωση|κλεισιμο|αναζητηση|μενου|εμφανιση|δειτε|δεσ|προβολη|λεπτομερειεσ|περισσοτερα|λιγοτερα|επεξεργασια|αλλαγη|εφαρμογη|κουπονι\w*|κωδικοσ|φιλτρα|ταξινομηση|μεγεθοσ|χρωμα|ποσοτητα|αυξηση|μειωση|βοηθεια|παραλειψη|οχι|ευχαριστω|απορριψη|επιλογη|επιλογεσ|επιλεξτε|επιλεξε|προηγουμενη|προηγουμενο|αγαπημενα|αρχικη|προιον\w*|τεμαχι\w*|τιμη
    |hinzufugen|zuruck|abbrechen|suchen?|anzeigen|andern|bearbeiten|ablehnen|nein|danke|grosse|farbe|menge|ajouter|retour|annuler|fermer|rechercher|voir|modifier|refuser|non|merci|taille|couleur|quantite|anadir|agregar|volver|cerrar|buscar|ver|editar|rechazar|gracias|talla|cantidad|aggiungi|indietro|annulla|chiudi|cerca|vedi|modifica|rifiuta|grazie|taglia|quantita|adicionar|voltar|fechar|pesquisar|recusar|obrigado|tamanho|quantidade)""", re.X)


WAY = re.compile(r"now|express|gift|invoice|cards?|credit|debit|paypal|visa|mastercard|maestro|amex|klarna|bank|transfer|cash|cod|rechnung|karte|kreditkarte|nachnahme|carte|bancaire|facture|tarjeta|factura|carta|fattura|cartao|fatura|τιμολογιο|καρτα|κάρτα|πιστωτικη|χρεωστικη|δωρο|αντικαταβολη|μετρητα|τραπεζικη|καταθεση")  # a way to pay: as a button it may order at once


def known(name: str, choice: bool = False) -> bool:
    """At the till: the whole name is made of words that neither order nor pay. One other word, and it asks."""
    p = " ".join(plain(even(name)).split())
    if AMOUNT.search(p) or loud(name) or HARD.search(read(name)) or JOINS.search(read(name)) or GIVES.search(read(name)) or re.search(r"\bnow\b|τωρα|jetzt|\bahora\b|\bagora\b|\badesso\b|maintenant", p):
        return False
    words_ = re.findall(r"[^\W\d_]+", p)
    return all(KNOWN.fullmatch(w) or OPTION.fullmatch(w) and (choice or not WAY.fullmatch(w)) or COLOUR.fullmatch(w) or re.fullmatch(PLACE, w) or re.fullmatch(r"x{0,4}[sl]|m|eu|us|uk", w) for w in words_) and (bool(words_) or bool(re.fullmatch(r"\d{1,3}(?:[.,]5)?|[-+−–×x]", p)))


def firm(name: str) -> bool:
    """It orders or pays by its own words; "Checkout" only goes there."""
    return not to_pay(name) and (pays(name) or bool(ORDER.search(read(name)) or HARD.search(read(name))))


def strict(name: str, there: bool) -> bool:
    """Where the amount is not clear nobody can say yes to this one; the others are asked with that said."""
    return firm(name) or there and (loud(name) or bool(FINAL.search(read(name))))


FIELD = re.compile(r"name|address|street|city|town|post|zip|phone|mobile|mail|coupon|voucher|promo|code|note|comment|search|country|region|state|company|date|quantity|size|colou?r|number|floor|ονομα|επωνυμ|διευθυνσ|οδοσ|πολη|κωδικ|τηλεφων|κινητο|κουπονι|σχολι|σημειωσ|αναζητ|χωρα|νομοσ|εταιρ|ημερομην|ποσοτ|μεγεθ|χρωμα|αριθμ|οροφ|strasse|stra(?:ss|ß)e|stadt|plz|telefon|land|datum|menge|nom|adresse|rue|ville|telephone|pays$|nombre|direccion|calle|ciudad|telefono|pais|nome|indirizzo|citta|cap|paese|endereco|cidade|telefone|morada")


NOTES = re.compile(r"(?:(?:your|purchase|track|the) )?(?:order|booking|reservation) (?:number|no\.?|id|code|reference)|(?:κωδικοσ|αριθμοσ) (?:τησ )?(?:παραγγελιασ?|κρατησησ?)|(?:bestellnummer|auftragsnummer|numero de (?:commande|pedido|reserva)|numero (?:ordine|d.ordine|do pedido))|notes about your (?:order|delivery)|send to|go to page|(?:order|delivery) (?:notes?|comments?|instructions?)(?: ?\(\w+\))?|(?:σημειωσεισ|σχολια) (?:για την |τησ )?παραγγελιασ?(?: ?\(\w+\))?")


LABEL = re.compile(r"(?:confirm|repeat|verify|επιβεβαιωση|επαναληψη|confirmer|confirmez|confirmar|confirma|conferma|bestatigen|wiederholen)(?: [^\W\d_]+){0,2} (?:e-?mail|email address|phone|phone number|τηλεφων\w*|adresse|telefon\w*|telephone|correo|indirizzo)(?: ?\(\w+\))?|(?:e-?mail|telefon)(?:-adresse)? (?:bestatigen|wiederholen)|address line \d")


def acts(name: str) -> bool:
    """A "field" with the name of something to press."""
    t = read(name)
    if NOTES.fullmatch(" ".join(plain(even(name)).split())):
        return False
    if pays(name) or HARD.search(t) or to_pay(name) or FINAL.search(t):
        return True
    return bool(ORDER.search(t) or GOES.search(t) or GIVES.search(t) or JOINS.search(t)) and not LABEL.fullmatch(" ".join(plain(even(name)).split()))


def decide(name: str, kind: str, there: bool, done: bool, texts: list[str]) -> str:
    """While the person buys, for Windows, Linux and Mac alike: "" press it, "ask" name it in a question, "pay" a question with the site and the amounts.
    kind, as the page calls it: button, link, choice, field, text. there: this page may be the one that pays. done: the whole page was read."""
    t = read(name)
    if kind == "field" and NOTES.fullmatch(" ".join(plain(even(name)).split())):
        return ""
    if HARD.search(t) and not pays(name) and not to_pay(name):
        return "ask" if kind == "field" and there else ""  # only the person presses these; they are stopped before
    if kind == "field" and not firm(name) and not GOES.search(t) and not FINAL.search(t) and (not there or FIELD.search(plain(even(name))) or known(name)):
        return ""
    if kind == "choice" and (picks if there else plainly)(name) and not (there and FINAL.search(t)):
        return ""
    if done and onward(name):
        return "ask" if carded(texts) else ""
    if there:
        return "" if known(name) else "ask" if kind == "field" and not firm(name) else "pay"
    if (idle(name) or known(name)) and not firm(name) and not FINAL.search(t):
        return ""
    if pays(name) or to_pay(name) or loud(name):
        return "pay" if firm(name) or any(figures(x) for x in texts) else "ask"
    if kind in ("link", "text"):
        return "ask" if FINAL.search(t) else ""
    return "ask"


def plainly(name: str) -> bool:
    """A page says this is a choice. It counts as one while no word of it orders, pays, joins or goes on."""
    t = read(name)
    return not (loud(name) or HARD.search(t) or JOINS.search(t) or GIVES.search(t))


ORDERS = re.compile(r"\bταμειο\b|(?:ολοκληρωση|επιβεβαιωση|ελεγχοσ|συνοψη) (?:τησ )?(?:παραγγελιασ|αγορασ|κρατησησ)|\bcaisse\b|\bcaja\b|\bcassa\b|\bcaixa\b|\b(?:review|confirm|complete|place) (?:your |my |the )?(?:order|booking|reservation)|\border (?:review|summary|confirmation)|bestellubersicht|bestellung (?:prufen|abschlie(?:ss|ß)en)|(?:resume|recapitulatif) de (?:la |votre )?commande|(?:resumen|finalizar) (?:del? )?(?:tu |su )?(?:pedido|compra)|riepilogo (?:dell.)?ordine|resumo d[oa] (?:pedido|compra)")
HOW = re.compile(r"αντικαταβολ|cash on delivery|\bcod\b|\bklarna\b|\bafterpay\b|\bpay ?later\b|\bapple pay\b|\bgoogle pay\b|nachnahme|kauf auf rechnung|contre.?remboursement|contra ?reembolso|contrassegno|\bpay (?:by|with|on) (?:card|invoice|delivery|arrival)|πληρωμη (?:με|κατα)|τραπεζικη καταθεση")


ANY_SUM = re.compile(r"\b(?:amount|ποσο)\b")  # enough to call it a till, too little to call it the total


def till(title: str, texts: list[str]) -> bool:
    """The page where the money leaves: there "Checkout" may be the payment itself and not only the way to it."""
    some = glue(texts)
    return bool(SHOP.search(plain(title)) or ORDERS.search(plain(title)) or any(SAVED.search(p) for p in map(plain, spans(texts))) or any((TOTAL.search(p) or ANY_SUM.search(p)) and AMOUNT.search(p) for p in map(plain, some))
                or any((TOTAL.search(plain(a)) or ANY_SUM.search(plain(a))) and len(b) <= 14 and AMOUNT.search(plain(b)) for a, b in zip(some, some[1:])))


def cents(number: str) -> int:
    """"1.249,5", "1,249.50" and "1249.5" are the same money. One or two digits after the last sign are cents, three are thousands."""
    x = number.strip(".,")
    m = re.fullmatch(r"(.*\d)[.,](\d{1,2})", x)
    whole, rest = (m[1], m[2].ljust(2, "0")) if m else (x, "00")
    return int(re.sub(r"\D", "", whole) + rest)


def figures(text: str) -> list[int]:
    """The amounts of a text, in cents."""
    return [cents(re.search(r"\d[\d.,]*", m[0])[0]) for m in AMOUNT.finditer(plain(" ".join(str(text).split())))]


def pieces(t: str) -> str:
    """A line of a page for a question. A long one is cut, but every amount and every total stays in it."""
    p = plain(t)
    t = t if len(t) == len(p) else p
    if len(t) <= 160:
        return t
    spots: list[list[int]] = []
    for m in sorted([*AMOUNT.finditer(plain(t)), *TOTAL.finditer(plain(t)), *ANY_SUM.finditer(plain(t))], key=lambda m: m.start()):
        a, b = max(0, m.start() - 40), min(len(t), m.end() + 40)
        if spots and a <= spots[-1][1]:
            spots[-1][1] = max(b, spots[-1][1])
        else:
            spots.append([a, b])
    return " … ".join(t[a:b] for a, b in spots)


def glue(texts: list[str]) -> list[str]:
    """Pages cut a price into pieces: "€", "45", ".00". Neighbours that make one amount become one text again."""
    out: list[str] = []
    run: list[str] = []

    def end() -> None:
        if run and any(PIECE_COIN.fullmatch(x) for x in run) and any(x[-1].isdigit() for x in run):
            t = run[0]
            for x in run[1:]:
                cents = re.fullmatch(r"\d{2}", x) and re.search(r"\d$", t) and not re.search(r"[.,]\d{1,2}$", t)  # small raised digits beside the price
                t += x if re.match(r"[.,]\d", x) else f".{x}" if cents else f" {x}"
            out.append(t)
        else:
            out.extend(run)
        run.clear()
    for t in texts:
        t = " ".join(even(str(t)).split())
        p = plain(t)
        if not t:
            continue
        if re.match(r"[.,]\d{1,2}(?!\d)", t) and not run and out and out[-1][-1:].isdigit():
            out[-1] += t
        elif PIECE_COIN.fullmatch(p) or re.fullmatch(r"[.,]?\d[\d.,]*", t):
            run.append(t)
        else:
            end()
            out.append(t)
    end()
    return out


def coins(t: str) -> set[str]:
    """Which money a text speaks of."""
    out = set()
    for m in AMOUNT.finditer(plain(t)):
        c = re.sub(r"[\d.,\s]", "", m[0])
        out.add(next((n for n, some in (("eur", "€ eur euro euros ευρω"), ("usd", "$ usd"), ("gbp", "£ gbp"), ("czk", "czk kc"), ("pln", "pln zl")) if c in some.split()), c))
    return out


def bill(texts: list[str]) -> str:
    """The amounts a page shows, the total first. "" when there is none, or too many to tell: then nobody can say yes to it."""
    total, all_, before = [], [], ""
    for t in texts:
        t = " ".join(str(t).split())
        if AMOUNT.search(plain(t)):
            short = len(t) <= 12  # the amount alone: what it is for stands before it
            about = plain(f"{before} {t}" if short else t)
            (total if TOTAL.search(about) and not SPARED.search(about) else all_).append(f"{pieces(before)[-80:]} {t}".strip() if short else pieces(t))
        elif TOTAL.search(plain(before)) and not re.search(r"\d", before) and len(t) <= 40 and re.search(r"\d", t) and not re.search(r"\d", COUNTED.sub(" ", plain(t))):
            t = f"{before} {t}"  # "Total", "incl. 24% VAT", "45,00 €"
        before = t
    some = list(dict.fromkeys(total or all_))
    if total and all_:
        most = max(all_, key=lambda t: max(figures(t), default=0))
        if max(figures(most), default=0) > max(x for t in total for x in figures(t) or [0]):
            some.append(most)  # a page may write the real price beside a small "total"
        had = {c for t in total for c in coins(t)}
        for t in sorted(all_, key=lambda t: -max(figures(t), default=0)):
            if new := coins(t) - had:  # a number in other money says nothing about which one is larger
                some.append(t)
                had |= new
    if len(some) > 7:
        return ""
    some += [pieces(line(t, 2000)) for t in texts if AGAIN.search(plain(even(str(t))))][:4]  # what is paid again and again
    some = list(dict.fromkeys(some))
    return "\n".join(some) if len(some) <= 10 and sum(map(len, some)) <= 1000 else ""


AGAIN = re.compile(r"\brenews?\b|\bauto.?renew|\bevery (?:month|year|week|\d+ (?:months|weeks|days))|\b(?:per|a|each) (?:month|year|week)\b|/ ?(?:mo|month|yr|year|week|monat|jahr|mois|an|mes|ano|mese|anno|μηνα|ετοσ|χρονο)\b|\b(?:monthly|yearly|annually)\b|\buntil (?:you )?cancel|αυτοματη ανανεωση|ανανεωνεται|(?:καθε|τον|ανα|το) (?:μηνα|χρονο|ετοσ|εβδομαδα)\b|\b(?:jeden|pro) (?:monat|jahr)|verlangert sich|\bpar (?:mois|an)\b|\bchaque mois|\bse renouvelle|\b(?:al|por|cada) (?:mes|ano)\b|\bse renueva|\b(?:al|ogni) (?:mese|anno)\b|\bsi rinnova|\brenova-se")
PIECE_COIN = re.compile(rf"(?:{COIN})", re.I)
COUNTED = re.compile(r"\(\s?\d{1,3}\s?\)|\d[\d.,]{0,24}\s?(?:%|(?:items?|products?|pieces?|pcs|articles?|artikel|produkte?|produits?|articulos?|productos?|articoli|prodotti|artigos?|produtos?|nights?|nuits?|nachte?|noches?|notti|noites?|days?|adults?|guests?|people|persons?|reviews?|points?|stars?|hours?|minutes?|kg|g|τεμαχι\w*|προιοντ\w*|ειδ(?:οσ|η)|νυχτ\w*|διανυκτερευσ\w*|ημερ\w*|ατομ\w*|ενηλικ\w*|κριτικ\w*|ποντ\w*|αξιολογησ\w*|ωρ\w*|λεπτ\w*)(?![^\W\d_]))")


def unknown(texts: list[str]) -> list[str]:
    """Lines with a total and a number that is not known here as money, like "Total 249,-" or "Total ฿2490". Only a count of things or a percentage is let through."""
    out, before = [], ""
    for t in texts:
        t = " ".join(str(t).split())
        p = plain(t)
        both = p if TOTAL.search(p) or ANY_SUM.search(p) else f"{plain(before)} {p}" if len(t) <= 14 and not AMOUNT.search(plain(before)) and re.match(r"\W{0,3}(?:[^\W\d_]{1,4}\W{0,2})?\d", p) else ""
        if not AMOUNT.search(p) and (TOTAL.search(both) or ANY_SUM.search(both)) and re.search(r"\d", COUNTED.sub(" ", p)):
            out.append(pieces(t) if both == p else f"{pieces(before)[-80:]} {t}")
        before = t
    return list(dict.fromkeys(out))


def loose(texts: list[str]) -> bool:
    """A total without its amount, on a page where no total has one."""
    alone, before, skipped = False, "", False
    for t in [*texts, ""]:
        p = plain(t)
        if not skipped and len(t) <= 40 and TOTAL.search(before) and not re.search(r"\d", before) and re.search(r"\d", p) and not re.search(r"\d", COUNTED.sub(" ", p)):
            skipped = True  # "Total", "incl. 24% VAT", "45,00 €"
            continue
        was, skipped = skipped, False
        if (TOTAL.search(before) or ANY_SUM.search(before)) and not AMOUNT.search(before) and not re.search(r"\d", COUNTED.sub(" ", before)):
            if len(t) <= 14 and re.search(r"\d", COUNTED.sub(" ", p)):
                if TOTAL.search(before) and (not was or AMOUNT.fullmatch(p.strip())):  # after a skipped line only the money alone counts as its amount
                    return False
                if TOTAL.search(before):
                    return True
                before = p
                continue  # "Amount" has its number; it says nothing about a total without one
            alone = alone or len(before) <= 40 and not COUNTED.search(before) and "%" not in before
        if TOTAL.search(p) and AMOUNT.search(p):
            return False
        before = p
    return alone


def due(name: str, texts: list[str], buttons: list[str]) -> tuple[str, bool]:
    """(what the question before a payment shows, may it be asked at all). name: the button that is pressed. ("", True): the page shows no amount anywhere."""
    import lang
    if any(re.search(r"\d", str(t)[2000:]) and re.search(COIN, plain(str(t)[2000:22000]) if len(str(t)) < 22000 else "€", re.I) for t in texts):
        return "", False  # an amount in the depth of an endless text
    texts, name = glue([str(t)[:2000] for t in texts]), name[:300]
    much, own = bill(texts), figures(name)
    if loose(texts):  # "Total" stands there and its amount is not to be found
        return "", False
    there = [x for t in buttons for x in figures(t)]
    odd = unknown(texts)
    if len(odd) > 4:
        return "", False
    if odd:  # the question names it next to what is known; alone it is not enough for a yes
        if not much:
            return "", False
        much += "\n" + "\n".join(odd)
    if not much:
        return "", not (own or there or any(figures(t) for t in texts))
    if set(own) - set(figures(much)):
        return "", False  # the button says another amount than the page
    more = list(dict.fromkeys(m[0] for t in buttons for m in AMOUNT.finditer(plain(" ".join(str(t).split()))) if set(figures(m[0])) - set(figures(much))))
    if len(more) > 6:
        return "", False
    return much + (lang.say(f"\nΣε άλλα κουμπιά: {', '.join(more)}", f"\nOn other buttons: {', '.join(more)}") if more else ""), True


SHOP = re.compile(r"checkout|πληρωμ\w*|payments?|paiements?|bezahl\w*|zahlung\w*|pagos?\b|pagament\w*|\bkasse\b", re.I)


def sealed(title: str) -> bool:
    """A private window, or one that shows a code or a password: it stays closed, also after a yes."""
    return bool(NEVER.search(plain(title)) or hush(title))


def personal(title: str, buying: bool = False) -> str:
    """"bank" (also payments and sign-in), "mail" (also messages) or "": pages where every single step waits for a yes.
    buying: the person asked for exactly that. A checkout is then a "shop": one yes for that shop, and after it only texts and the payment itself ask."""
    t = plain(title)
    if sealed(title):
        return ""
    if SHUT.search(t):
        return "shop" if buying and not SHUT.search(rest := SHOP.sub(" ", t)) and not PRIVATE.search(rest) else "bank"
    return "mail" if PRIVATE.search(t) else ""


MODELS = {"haiku": r"haiku|χαικου|huiku|xaikou", "sonnet": r"sonnet|σονετ|σοννετ", "opus": r"opus|οπουσ", "fable": r"fable|φειμπλ|φαμπλ"}  # what people call them, in plain() letters
