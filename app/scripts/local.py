"""A model of the person's own instead of the Claude plan: Ollama or LM Studio, on this computer or on a server of theirs, or any model of OpenRouter with their own key.
Claude Code itself talks to it, only the address changes. The sign-in of the Claude account never goes to that address. A key is typed in a small window of its own (keys.py)
and stays in the Credential Manager of Windows: not in a file, not in the history, and it goes only to the address it was given for."""
from __future__ import annotations

import ipaddress
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

import lang
import screen as s

say = lang.say
HERE = (("Ollama", "http://localhost:11434"), ("LM Studio", "http://localhost:1234"))
ROUTER = "https://openrouter.ai/api"
LIST: dict = {}  # the models of OpenRouter, with their prices, for an hour
TAILNET = ipaddress.ip_network("100.64.0.0/10")  # Tailscale: private and already encrypted
ON: dict = {}  # {'url', 'model'} while a local model does the thinking


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None  # an address that sends us on to another one is not followed


def address(text: str) -> str:
    """The address, clean, or Stop with the reason. Pictures of the screen go there: without https only to this computer or a private network."""
    t = text.strip().strip("<>\"'")
    t = t if "://" in t else "http://" + t
    try:
        p = urllib.parse.urlsplit(t)
        host, port = (p.hostname or "").lower(), p.port
    except ValueError:
        host = ""
    if not host or p.scheme not in ("http", "https") or p.username or p.password or p.query or p.fragment or not re.fullmatch(r"[a-z0-9.:-]+", host):
        raise s.Stop(say("Αυτή η διεύθυνση δεν είναι σωστή. Π.χ. http://localhost:11434", "This address is not right. For example http://localhost:11434"))
    if p.scheme == "http":
        try:
            ip = ipaddress.ip_address(host)
            near = ip.is_loopback or (ip.is_private and not ip.is_unspecified and not ip.is_link_local) or (ip.version == 4 and ip in TAILNET)
        except ValueError:
            near = host == "localhost" or host.endswith(".ts.net")
        if not near:
            raise s.Stop(say("Εκεί θα πήγαιναν εικόνες της οθόνης σου χωρίς κλείδωμα. Βάλε διεύθυνση με https, ή σύνδεσε τον server με Tailscale.",
                             "Pictures of your screen would go there unlocked. Use an address with https, or connect the server with Tailscale."))
    path = re.sub(r"/(?:v1/?)?$", "", p.path)
    if path and not re.fullmatch(r"(?:/[\w.-]+)+", path):
        raise s.Stop(say("Αυτή η διεύθυνση δεν είναι σωστή. Π.χ. http://localhost:11434", "This address is not right. For example http://localhost:11434"))
    return f"{p.scheme}://{f'[{host}]' if ':' in host else host}{f':{port}' if port else ''}{path}"


def host(url: str) -> str:
    return urllib.parse.urlsplit(url).netloc.lower()


def key(url: str) -> str:
    return __import__("keys").read(host(url))


def get(url: str, wait: float = 3) -> dict:
    r = urllib.request.Request(url, headers={"User-Agent": "ClaudeDive", **({"Authorization": f"Bearer {k}"} if (k := key(url)) else {})})
    with urllib.request.build_opener(urllib.request.ProxyHandler({}), Stay).open(r, timeout=wait) as f:
        got = json.loads(f.read(8_000_000))
    return got if isinstance(got, dict) else {}


def within(wait: float, f, *a, **o):
    """f(*a), but never longer than wait seconds in all: a server that sends one letter at a time would hold a plain timeout for ever."""
    import http.client
    import threading
    got: list = []

    def run() -> None:
        try:
            got.append((f(*a, **o), None))
        except http.client.HTTPException as e:
            got.append((None, OSError(type(e).__name__)))
        except Exception as e:  # noqa: BLE001 - it is raised again below, in the thread that asked
            got.append((None, e))
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(wait)
    if not got:
        raise OSError("too slow")
    if got[0][1]:
        raise got[0][1]
    return got[0][0]


def models(url: str, wait: float = 3) -> list[str]:
    """The names of the models there, or [] when nobody answers."""
    try:
        rows = within(wait + 1, get, url + "/v1/models", wait).get("data")
    except (OSError, ValueError, urllib.error.URLError):
        return []
    return [r["id"] for r in (rows if isinstance(rows, list) else []) if isinstance(r, dict) and isinstance(r.get("id"), str) and re.fullmatch(r"\w[\w.:/@-]{0,90}", r["id"]) and not re.search(r"embed|rerank|whisper", r["id"], re.I)][:30]


def found(live) -> list[tuple[str, str, list[str]]]:
    """(name, address, models) of every place that answers now."""
    own = live.keep.get("local", {}).get("url", "")
    places = [*HERE, *([(urllib.parse.urlsplit(own).hostname, own)] if own and own not in [u for _, u in HERE] else [])]
    return [(n, u, m) for n, u in places if (m := models(u, 1.5))]


def rows(live) -> list[list[str]]:
    out = [["Claude", (say("Τώρα · ", "Now · ") if not ON else "") + say("Ο λογαριασμός σου", "Your account"), "off"]]
    if ON.get("url") == ROUTER:
        out.append([ON["model"][:44], say("Τώρα · ", "Now · ") + "OpenRouter", f"{ROUTER} {ON['model']}"])
    return out + [[m[:44], (say("Τώρα · ", "Now · ") if ON.get("model") == m and ON.get("url") == u else "") + n, f"{u} {m}"] for n, u, some in found(live) for m in some]


def env() -> dict:
    """What a started Claude Code gets to know. The keys and sign-ins of the real account are taken out, not only covered."""
    if not ON:
        __import__("limits").guard()
        return dict(os.environ)
    out = {k: v for k, v in os.environ.items() if not re.match(r"ANTHROPIC_|CLAUDE|OPENROUTER_|AWS_|GOOGLE_|AZURE_", k, re.I)}
    m = ON["model"]
    return out | {"ANTHROPIC_BASE_URL": ON["url"], "ANTHROPIC_AUTH_TOKEN": key(ON["url"]) or "local", "ANTHROPIC_API_KEY": "", "ANTHROPIC_MODEL": m, "ANTHROPIC_SMALL_FAST_MODEL": m, "ANTHROPIC_DEFAULT_HAIKU_MODEL": m,
                  "ANTHROPIC_DEFAULT_SONNET_MODEL": m, "ANTHROPIC_DEFAULT_OPUS_MODEL": m, "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "NO_PROXY": urllib.parse.urlsplit(ON["url"]).hostname or ""}


def who(model: str) -> str:
    return ON.get("model") or model


def load(live) -> None:
    """At the start: what the person chose, when it is still a good address."""
    kept = live.keep.get("local", {})
    ON.clear()
    if kept.get("on") and kept.get("model"):
        try:
            ON.update(url=address(kept["url"]), model=kept["model"])
        except (s.Stop, KeyError, TypeError):
            live.keep["local"] = {}


def restart(live) -> None:
    import threading

    import limits
    if live.links:  # they were started with the other model
        live.links.stop()
    if live.maker and live.maker.p:
        live.maker.p.kill()
        live.maker.p = None
    if live.brain:
        live.brain.use(live.brain.quick)
        if ON or not limits.held():
            threading.Thread(target=live.brain.warm, daemon=True).start()


def market() -> dict[str, tuple[float, float]]:
    """Models of OpenRouter that see pictures and use tools: name -> dollars for a million tokens in and out."""
    import time
    if not LIST or time.time() - LIST["at"] > 3600:
        out, price = {}, lambda m, k: float((m.get("pricing") or {}).get(k) or 0) * 1e6
        rows_ = within(20, get, ROUTER + "/v1/models", 12).get("data")
        for m in rows_ if isinstance(rows_, list) else []:
            try:
                if "image" in m["architecture"]["input_modalities"] and "text" in m["architecture"]["output_modalities"] and "tools" in (m.get("supported_parameters") or []) \
                        and re.fullmatch(r"\w[\w.:/@-]{0,90}", m["id"]) and not m["id"].endswith(":batch") and price(m, "prompt") >= 0 and price(m, "completion") >= 0:
                    out[m["id"]] = round(price(m, "prompt"), 3), round(price(m, "completion"), 3)
            except (KeyError, TypeError, ValueError):
                continue
        LIST.update(at=time.time(), models=out)
    return LIST["models"]


def cost(p: tuple[float, float]) -> str:
    return say("δωρεάν, με όρια του OpenRouter", "free, with limits of OpenRouter") if p == (0, 0) else say(f"${p[0]:g} μέσα, ${p[1]:g} έξω, ανά εκατ. tokens", f"${p[0]:g} in, ${p[1]:g} out, per million tokens")


def shelf() -> list[list[str]]:
    try:
        some = market()
    except (OSError, ValueError):
        return []
    return [[n[:44], (say("Τώρα · ", "Now · ") if ON.get("url") == ROUTER and ON.get("model") == n else "") + cost(p), n] for n, p in sorted(some.items(), key=lambda x: (not x[0].startswith("anthropic/"), sum(x[1])))]


def ask_key(live, where: str) -> bool:
    """Opens the small window for the key; it saves it by itself, here comes only that it did."""
    turn = live.turn
    live.answer(say("Βάλε το κλειδί στο μικρό παράθυρο. Μένει μόνο σε αυτόν τον υπολογιστή.", "Put the key in the small window. It stays only on this computer."), hold=8)
    return __import__("keys").window(where, lambda: turn == live.turn)


def router(live, text: str) -> None:
    """/openrouter: a model of OpenRouter, paid by the person's own account there."""
    t = text.strip()
    if s.plain(t) in ("off", "claude", "κλειστο", "κλεισε"):
        return do(live, "off")
    if s.KEYLIKE.search(t):
        raise s.Stop(say("Μην γράφεις το κλειδί εδώ. Γράψε /openrouter κλειδί και θα ανοίξει το δικό του παράθυρο. Αφού το είδε αυτό το πεδίο, καλύτερα φτιάξε νέο.", "Do not write the key here. Write /openrouter key and its own window opens. This field has seen it, so better make a new one."))
    if s.plain(t) in ("key", "κλειδι", "νεο κλειδι", "new key"):
        return live.answer(say("Το κλειδί φυλάχτηκε.", "The key is kept.") if ask_key(live, host(ROUTER)) else say("Δεν άλλαξε κάτι.", "Nothing was changed."))
    if s.plain(t) in ("forget", "ξεχασε", "σβησε κλειδι", "delete key"):
        if ON.get("url") == ROUTER:
            do(live, "off")
        __import__("keys").forget(host(ROUTER))
        return live.answer(say("Έσβησα το κλειδί από αυτόν τον υπολογιστή. Αν θέλεις, κατάργησέ το και στο openrouter.ai.", "The key is deleted from this computer. You can also cancel it at openrouter.ai."))
    try:
        some = market()
    except (OSError, ValueError):
        raise s.Stop(say("Δεν απαντάει το OpenRouter", "OpenRouter does not answer")) from None
    if not t:
        t = "anthropic/claude-haiku" if any(n.startswith("anthropic/claude-haiku") for n in some) else ""
    fits = [n for n in some if n == t] or sorted((n for n in some if t and s.plain(t).replace(" ", "-") in s.plain(n)), reverse=True)
    if not fits:
        raise s.Stop(say("Δεν βρήκα τέτοιο μοντέλο που να βλέπει εικόνες. Γράψε /openrouter και διάλεξε", "I found no such model that sees pictures. Write /openrouter and choose"))
    name = fits[0]
    if not key(ROUTER) and not ask_key(live, host(ROUTER)):
        raise s.Stop(say("Χωρίς κλειδί μένω στο Claude. Το φτιάχνεις στο openrouter.ai/settings/keys", "Without a key I stay with Claude. You make one at openrouter.ai/settings/keys"))
    try:
        within(14, get, ROUTER + "/v1/key", 10)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            __import__("keys").forget(host(ROUTER))
            raise s.Stop(say("Το OpenRouter δεν δέχτηκε το κλειδί. Γράψε /openrouter ξανά", "OpenRouter did not accept the key. Write /openrouter again")) from None
        raise s.Stop(say("Δεν απαντάει το OpenRouter", "OpenRouter does not answer")) from None
    except (OSError, ValueError):
        raise s.Stop(say("Δεν απαντάει το OpenRouter", "OpenRouter does not answer")) from None
    if not live.sure("local", say(f"Να σκέφτεται το {name} μέσω OpenRouter;\nΧρέωση στον λογαριασμό σου εκεί: {cost(some[name])}. Οι εικόνες της οθόνης και όσα λες θα πηγαίνουν στο OpenRouter και σε όποιον τρέχει το μοντέλο.",
                                  f"Let {name} think, through OpenRouter?\nPaid from your account there: {cost(some[name])}. Pictures of the screen and what you say will go to OpenRouter and to whoever runs the model.")
                     + ("" if name.startswith("anthropic/") else say(" Το OpenRouter εγγυάται ότι δουλεύουν μόνο τα μοντέλα της Anthropic.", " OpenRouter guarantees only the models of Anthropic.")), host(ROUTER)):
        raise s.Stop(say("Μένω στο Claude", "I stay with Claude"))
    take(live, ROUTER, name, "/openrouter claude")


def take(live, url: str, name: str, back: str) -> None:
    ON.clear()
    ON.update(url=url, model=name)
    live.keep["local"] = {"url": url, "model": name, "on": True}
    live.save()
    restart(live)
    live.answer(say(f"Δουλεύω με το {name}. Για να γυρίσω: {back}", f"I work with {name}. To go back: {back}"))


def do(live, text: str) -> None:
    t = text.strip()
    if t.startswith(ROUTER):
        return router(live, t[len(ROUTER):])
    if s.plain(t) in ("off", "claude", "κλειστο", "κλεισε", "οχι", "aus", "apagado", "spento", "desligado"):
        ON.clear()
        live.keep["local"] = {**live.keep.get("local", {}), "on": False}
        live.save()
        restart(live)
        return live.answer(say("Δουλεύω πάλι με το Claude.", "I work with Claude again."))
    first, _, want = t.partition(" ")
    if t and ("://" in first or re.match(r"[\w.-]+:\d+", first) or re.fullmatch(r"[\w-]+(?:\.[\w-]+)+", first) and re.search(r"[a-z]", first.rsplit(".", 1)[-1]) and not models_named(live, t)):
        url = address(first)
        some = models(url, 6)
        if not some and url.startswith("https:") and not key(url) and ask_key(live, host(url)):
            some = models(url, 6)
        if not some:
            raise s.Stop(say(f"Δεν απαντάει κάποιο μοντέλο στο {url}. Τρέχει το Ollama ή το LM Studio εκεί;", f"No model answers at {url}. Is Ollama or LM Studio running there?"))
        name = next((m for m in some if m == want.strip()), "") or (some[0] if not want.strip() else "")
    else:
        places = found(live)
        if not places:
            raise s.Stop(say("Δεν βρήκα τοπικό μοντέλο. Άνοιξε το Ollama ή το LM Studio, ή γράψε τη διεύθυνση του server σου: /τοπικό http://…",
                             "I found no local model. Open Ollama or LM Studio, or write the address of your server: /local http://…"))
        url, name = next(((u, m) for _, u, some in places for m in some if s.plain(t) in s.plain(m)), ("", "")) if t else (places[0][1], places[0][2][0])
    if not name:
        raise s.Stop(say("Δεν βρήκα αυτό το μοντέλο εκεί", "This model is not there"))
    where = urllib.parse.urlsplit(url).hostname
    near = where in ("localhost", "127.0.0.1", "::1")
    open_ = url.startswith("http:") and not near and not where.endswith(".ts.net") and not (re.fullmatch(r"[\d.]+", where) and ipaddress.ip_address(where) in TAILNET)
    if not live.sure("local", say(f"Να σκέφτεται το {name} αντί για το Claude;\n", f"Let {name} do the thinking instead of Claude?\n") + (
            say("Τρέχει σε αυτόν τον υπολογιστή.", "It runs on this computer.") if near else say(f"Οι εικόνες της οθόνης και όσα λες θα πηγαίνουν στο {where}.", f"Pictures of the screen and what you say will go to {where}."))
            + (say(" Η σύνδεση δεν είναι κλειδωμένη: μόνο στο δίκτυο του σπιτιού σου.", " The connection is not locked: only in your own home network.") if open_ else "")
            + say(" Κάνει πιο πολλά λάθη από το Claude, και η Anthropic δεν υποστηρίζει άλλα μοντέλα στο Claude Code.", " It makes more mistakes than Claude, and Anthropic does not support other models in Claude Code."), host(url)):
        raise s.Stop(say("Μένω στο Claude", "I stay with Claude"))
    take(live, url, name, say("/τοπικό claude", "/local claude"))


def models_named(live, t: str) -> bool:
    return any(t == m for _, _, some in found(live) for m in some)
