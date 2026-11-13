"""Shared helpers: LaTeX -> native Word equations (OMML) and a small Markdown -> DOCX
converter (headings, paragraphs, bullets, numbered lists, tables, $$math$$)."""
from __future__ import annotations

import copy
import re

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from latex2mathml.converter import convert as l2m
from lxml import etree

XSL = r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL"
_xslt = etree.XSLT(etree.parse(XSL))


def omml(latex: str):
    """Return an <m:oMath> element for a LaTeX string."""
    mml = l2m(latex)
    tree = etree.fromstring(mml.encode("utf-8"))
    res = _xslt(tree)
    return copy.deepcopy(res.getroot())


def add_math(paragraph, latex: str):
    paragraph._p.append(omml(latex))
    return paragraph


INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\$[^$]+\$)")


def add_rich(paragraph, text: str, size=None):
    """Add text with **bold**, *italic*, `code` and $inline math$."""
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = paragraph.add_run(part[2:-2]); r.bold = True
        elif part.startswith("$") and part.endswith("$") and len(part) > 2:
            add_math(paragraph, part[1:-1]); continue
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = paragraph.add_run(part[1:-1]); r.italic = True
        elif part.startswith("`") and part.endswith("`"):
            r = paragraph.add_run(part[1:-1]); r.font.name = "Consolas"
        else:
            r = paragraph.add_run(part)
        if size:
            r.font.size = Pt(size)
    return paragraph


def set_cell_borders(table):
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = tblPr.find(qn("w:tblBorders"))
    if borders is None:
        borders = etree.SubElement(tblPr, qn("w:tblBorders"))
    for edge in ("top", "bottom", "insideH"):
        el = etree.SubElement(borders, qn(f"w:{edge}"))
        el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:color"), "000000")


def md_to_docx(doc, md: str, styles=None, table_font=8.5):
    """Very small Markdown subset converter used for the proposal."""
    st = {"h1": "Heading 1", "h2": "Heading 2", "h3": "Heading 3", "p": "Normal",
          "bullet": "List Bullet", "num": "List Number", "eq": "Normal"}
    st.update(styles or {})
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.strip():
            i += 1; continue
        if ln.startswith("$$"):
            body = ln[2:]
            while not body.rstrip().endswith("$$"):
                i += 1; body += " " + lines[i].strip()
            p = doc.add_paragraph(style=st["eq"])
            add_math(p, body.strip()[:-2].strip())
            i += 1; continue
        if ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            t = doc.add_table(rows=len(rows), cols=len(rows[0]))
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            t.autofit = False
            set_cell_borders(t)
            # column widths proportional to (sqrt of) content length
            lens = [max(len(r[c]) for r in rows) ** 0.5 + 1 for c in range(len(rows[0]))]
            tot = sum(lens)
            for c in range(len(rows[0])):
                for r in range(len(rows)):
                    t.cell(r, c).width = Cm(16.4 * lens[c] / tot)
            for r, row in enumerate(rows):
                for c, txt in enumerate(row):
                    cell = t.cell(r, c)
                    cell.text = ""
                    add_rich(cell.paragraphs[0], txt.replace("**", "") if r == 0 else txt,
                             size=table_font)
                    if r == 0:
                        for run in cell.paragraphs[0].runs:
                            run.bold = True
            doc.add_paragraph()
            continue
        m = re.match(r"^(#{1,3}) (.*)", ln)
        if m:
            doc.add_paragraph(m.group(2), style=st["h" + str(len(m.group(1)))])
            i += 1; continue
        if re.match(r"^\s*[-*] ", ln):
            add_rich(doc.add_paragraph(style=st["bullet"]), re.sub(r"^\s*[-*] ", "", ln))
            i += 1; continue
        if re.match(r"^\s*\d+\. ", ln):
            add_rich(doc.add_paragraph(style=st["num"]), re.sub(r"^\s*\d+\. ", "", ln))
            i += 1; continue
        if ln.startswith("> "):
            p = doc.add_paragraph(style=st["p"])
            add_rich(p, ln[2:]); p.paragraph_format.left_indent = Pt(18)
            for r in p.runs:
                r.italic = True
            i += 1; continue
        # paragraph: merge consecutive text lines
        buf = [ln.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
                r"^(#|\||\$\$|\s*[-*] |\s*\d+\. |> )", lines[i]):
            buf.append(lines[i].strip()); i += 1
        add_rich(doc.add_paragraph(style=st["p"]), " ".join(buf))
    return doc
