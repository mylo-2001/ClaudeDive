"""A text as a file: txt, Word, Excel or PDF, without Office. Lines with | between their parts become a table.
Everything is written as plain text: nothing in it can be a formula, a link or a macro."""
from __future__ import annotations

import html
import os
import re
import subprocess
import time
import zipfile
from pathlib import Path

import lang
import screen as s

say = lang.say
KINDS = (("pdf", r"\bpdf\b"), ("xlsx", r"\b(?:excel|xlsx?|εξελ|υπολογιστικο)\b"), ("docx", r"\b(?:word|docx?|γουορντ)\b"), ("txt", r"\b(?:txt|text file|κειμενου?|σημειωματαριο|notepad)\b"),
         ("pdf", r"\b(?:αρχειο|αρχεια|arxeio|arheio|file|fichier|datei|archivo|ficheiro|αναφορα|report)\b"))
MAKES = re.compile(r"\b(?:γραψ|γραφ|καν(?=['’ ])|φτιαξ|φτιαχν|αποθηκευ|κανε|βγαλ|βαλ|grap[sf]|ftia|kane|writ|mak|sav|creat|put|ecri|fai[st]|enregistr|cre|schreib|erstell|speicher|mach|escrib|haz|hac|guard|scriv|crea|fa[ir]|salv|escrev|faz|faç|θελω|thelo|want|need)\w*|\b(?:σε|ωσ|se|as|in|into|als|en|em|come|como)(?: ενα| ena| an?| ein| un| um)? (?:pdf|excel|xlsx|word|docx|txt|εξελ)\b")
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def kind(words: str) -> str:
    """'pdf' for 'γράψε τα σε ένα αρχείο', '' when no file is wanted."""
    t = s.plain(words)
    if re.match(r"(?:να )?(?:μου )?(?:υπενθυμ|θυμισ|θυμησ|remind|thimis|ypenth|πεσ μου να |tell me to |pes mou na )", t) and not re.search(r"\b(?:γραψεισ|φτιαξεισ|αποθηκευσεισ|κανεισ (?:ενα )?(?:pdf|excel|word|αρχειο))", t):
        return ""  # 'remind me to send the report' is only said, not written
    if not MAKES.search(t):
        return ""
    return next((k for k, r in KINDS if re.search(r, t)), "")


def cells(text: str) -> list[list[str]]:
    clean = lambda x: "".join(c for c in x if c.isprintable()).strip()
    out = []
    for line in text.splitlines():
        if not line.strip() or re.fullmatch(r"[\s|:-]+", line):
            continue
        out.append([clean(x) for x in line.strip().strip("|").split("|")])
    return out


def save(what: str, title: str, text: str, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", title).strip(" .")[:50] or "ClaudeDive"
    base, n = f"{time.strftime('%Y-%m-%d %H%M')} {name}", 1
    f = folder / f"{base}.{what}"
    while f.exists():
        n += 1
        f = folder / f"{base} {n}.{what}"
    rows = cells(text)
    {"txt": txt, "docx": docx, "xlsx": xlsx, "pdf": pdf}[what](f, title, rows)
    return f


def txt(f: Path, title: str, rows: list[list[str]]) -> None:
    f.write_text(f"{title}\n{time.strftime('%d/%m/%Y %H:%M')}\n\n" + "\n".join("  |  ".join(r) for r in rows) + "\n", encoding="utf-8-sig")


def pack(f: Path, main: str, sort: str, more: dict[str, str], types: str = "") -> None:
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/{main}" ContentType="application/vnd.openxmlformats-officedocument.{sort}.main+xml"/>{types}</Types>')
        z.writestr("_rels/.rels", XML + f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="{REL}/officeDocument" Target="{main}"/></Relationships>')
        for a, b in more.items():
            z.writestr(a, XML + b)


def docx(f: Path, title: str, rows: list[list[str]]) -> None:
    run = lambda t, size=22, bold=False: f'<w:p><w:pPr><w:spacing w:after="80"/></w:pPr><w:r><w:rPr>{"<w:b/>" if bold else ""}<w:sz w:val="{size}"/></w:rPr><w:t xml:space="preserve">{html.escape(t)}</w:t></w:r></w:p>'
    body, i = [run(title, 34, True), run(time.strftime("%d/%m/%Y %H:%M"), 18)], 0
    edge = "".join(f'<w:{x} w:val="single" w:sz="4" w:color="BFBFBF"/>' for x in ("top", "left", "bottom", "right", "insideH", "insideV"))
    while i < len(rows):
        if len(rows[i]) == 1:
            body.append(run(rows[i][0]))
            i += 1
            continue
        table = []
        while i < len(rows) and len(rows[i]) > 1:
            table.append(rows[i])
            i += 1
        n = max(map(len, table))
        wide = 9600 // n
        body.append(f'<w:tbl><w:tblPr><w:tblW w:w="{wide * n}" w:type="dxa"/><w:tblBorders>{edge}</w:tblBorders></w:tblPr><w:tblGrid>{f"<w:gridCol w:w=\"{wide}\"/>" * n}</w:tblGrid>' + "".join(
            "<w:tr>" + "".join(f'<w:tc><w:tcPr><w:tcW w:w="{wide}" w:type="dxa"/></w:tcPr>{run(c, 20, k == 0)}</w:tc>' for c in r + [""] * (n - len(r))) + "</w:tr>" for k, r in enumerate(table)) + "</w:tbl>" + run(" "))
    pack(f, "word/document.xml", "wordprocessingml.document", {"word/document.xml": f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{"".join(body)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/></w:sectPr></w:body></w:document>'})


def xlsx(f: Path, title: str, rows: list[list[str]]) -> None:
    n = max((len(r) for r in rows), default=1)
    cell = lambda at, look, v: f'<c r="{at}" s="{look}"><v>{v!r}</v></c>' if isinstance(v, (int, float)) and abs(v) < 1e15 else \
        f'<c r="{at}" s="{look}" t="inlineStr"><is><t xml:space="preserve">{html.escape(str(v)[:32000])}</t></is></c>'
    column = lambda c: chr(65 + c) if c < 26 else "A" + chr(65 + c - 26)
    lines = "".join(f'<row r="{i}">' + "".join(cell(f"{column(c)}{i}", 1 if i == 1 and len(r) > 1 else 2, v) for c, v in enumerate(r[:50])) + "</row>" for i, r in enumerate(rows, 1))
    wide = "".join(f'<col min="{c + 1}" max="{c + 1}" width="{min(60, max(12, max((len(str(r[c])) for r in rows if len(r) > max(c, 1)), default=40) + 2))}" customWidth="1"/>' for c in range(min(n, 50)))
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    pack(f, "xl/workbook.xml", "spreadsheetml.sheet", {
        "xl/workbook.xml": f'<workbook xmlns="{main}" xmlns:r="{REL}"><sheets><sheet name="ClaudeDive" sheetId="1" r:id="r1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="{REL}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="r2" Type="{REL}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'<styleSheet xmlns="{main}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
                         '<cellXfs count="3"><xf xfId="0"/><xf xfId="0" fontId="1" applyFont="1"/><xf xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{main}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{wide}</cols><sheetData>{lines}</sheetData></worksheet>'},
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>')


def pdf(f: Path, title: str, rows: list[list[str]]) -> None:
    """Edge, which every Windows has, prints a page that has no scripts and loads nothing."""
    edge = next((x for x in (Path(os.path.expandvars(p)) / "Microsoft/Edge/Application/msedge.exe" for p in ("%ProgramFiles(x86)%", "%ProgramFiles%")) if x.exists()), None)
    if not edge:
        raise s.Stop(say("Δεν βρήκα το Edge για να φτιάξω PDF", "I did not find Edge to make the PDF"))
    out, table = [], []

    def flush() -> None:
        if table:
            out.append("<table>" + "".join("<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{html.escape(c)}</{'th' if i == 0 else 'td'}>" for c in r) + "</tr>" for i, r in enumerate(table)) + "</table>")
            table.clear()
    for r in rows:
        if len(r) > 1:
            table.append(r)
        else:
            flush()
            out.append(f"<p>{html.escape(r[0])}</p>")
    flush()
    page = f.with_suffix(".tmp.html")
    page.write_text(f"""<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>{html.escape(title)}</title>
<style>@page{{size:A4;margin:16mm}}body{{font:10.5pt/1.45 "Segoe UI",sans-serif;color:#1d1c19}}h1{{font-size:19pt;margin:0 0 2pt}}.d{{color:#6b6960;margin:0 0 14pt}}table{{border-collapse:collapse;width:100%;margin:8pt 0 14pt}}
th,td{{border-bottom:.6pt solid #cfccc2;padding:5pt 7pt 5pt 0;text-align:left;vertical-align:top;overflow-wrap:anywhere}}th{{border-bottom:1.2pt solid #1d1c19}}tr{{break-inside:avoid}}thead{{display:table-header-group}}</style>
<h1>{html.escape(title)}</h1><p class="d">{time.strftime('%d/%m/%Y %H:%M')}</p>{''.join(out)}""", encoding="utf-8")
    own = s.STATE / f"edge-{time.time_ns()}"
    try:
        subprocess.run([str(edge), "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", f"--user-data-dir={own}", "--no-pdf-header-footer", f"--print-to-pdf={f}", page.as_uri()],
                       timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    except subprocess.TimeoutExpired:
        pass
    finally:
        page.unlink(missing_ok=True)
        import shutil
        shutil.rmtree(own, ignore_errors=True)
    if not f.exists():
        raise s.Stop(say("Δεν βγήκε το PDF", "The PDF was not made"))
