"""A table, slides or a text as Claude sends them, checked and cut to size for the program that takes them: Office on Windows (office.py), LibreOffice elsewhere (suite.py)."""
from __future__ import annotations

import re

# formulas that reach out of the sheet: to the web, to other files, to other programs
BAD = re.compile(r"\||\\\\|\\\[|translate\s*\(|copilot\s*\(|detectlanguage|stockhistory|filterxml|\bpy\s*\(|webservice|hyperlink|\bcall\s*\(|register|\bexec\s*\(|import[a-z]+\s*\(|\bimage\s*\(|indirect|\brtd\s*\(|\bdde|://|'\s*#|\.(?:xl[a-z]{1,2}|od[st]|csv)\b", re.I)
KINDS = ("sheet", "slides", "doc")


class Wrong(Exception):
    """What Claude sent cannot be used."""


class Outside(Exception):
    """A formula that reaches out of the sheet."""


def clean(step: dict, here: bool) -> dict:
    colour = step.get("color") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(step.get("color", ""))) else "#1F4E79"
    if "sheet" in step:
        rows = [[c if isinstance(c, (int, float, str)) or c is None else str(c) for c in r][:40] for r in step["sheet"] if isinstance(r, list)][:400] if isinstance(step["sheet"], list) else []
        if not any(rows):
            raise Wrong("needs exactly one of: a list of rows")
        if any(isinstance(c, str) and c[:1] in "=+-@" and BAD.search(c) for r in rows for c in r):
            raise Outside
        return {"do": "sheet", "rows": rows, "at": step["at"] if re.fullmatch(r"[A-Za-z]{1,3}[1-9]\d{0,5}", str(step.get("at", ""))) else "A1", "head": step.get("head", True) is True, "color": colour, "here": here,
                "over": here and step.get("over") is True}
    if "slides" in step:
        slides = [{"title": str(q.get("title", ""))[:200], "points": [str(z)[:400] for z in (q.get("points") if isinstance(q.get("points"), list) else [q.get("points", "")])][:12]} for q in step["slides"] if isinstance(q, dict)][:40] \
            if isinstance(step["slides"], list) else []
        if not slides:
            raise Wrong("needs exactly one of: a list of slides")
        return {"do": "slides", "slides": slides, "color": colour, "here": here}
    parts = [{"as": q.get("as") if q.get("as") in ("h", "h2", "p", "li") else "p", "text": str(q.get("text", ""))[:8000]} for q in step["doc"] if isinstance(q, dict)][:300] if isinstance(step["doc"], list) else \
        [{"as": "p", "text": z} for z in str(step["doc"]).split("\n") if z.strip()]
    if not parts:
        raise Wrong("needs exactly one of: a list of paragraphs")
    return {"do": "doc", "parts": parts, "here": here}


def told(got: dict) -> str:
    """The answer of the program, for Claude."""
    if got["ok"]:
        return f"Written into {'a new' if got['new'] else 'the open'} document {got['name']}." + (f" {got['bad']} cells show an error: correct them." if got.get("bad") else "")
    if got["why"] == "FULL":
        return 'There is something in those cells already; nothing was written. Choose a free "at", or add "over": true only if they asked to replace it.'
    return f"Office refused ({got['why'][:150]}); nothing was written. Try once more in a simpler form, or do it in the window."
