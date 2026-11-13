"""Generic IOS Press (FAIA) manuscript builder on top of dsie_paper_format.docx.

Content is a list of blocks; citations are written as [KEY] or [KEY1,KEY2] and are
numbered in order of first appearance (citation-sequence system). Reference
texts come from references/refs_verified.md (plus EXTRA_REFS for news sources).
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from lxml import etree

from docx_utils import add_math, add_rich

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "dsie_paper_format.docx"

EXTRA_REFS = {
    "CAIXIN2021": "Caixin Global, Power supply squeeze leads several Chinese provinces to impose "
                  "restrictions, 25 September 2021. https://www.caixinglobal.com/2021-09-25/"
                  "power-supply-squeeze-leads-several-chinese-provinces-to-impose-restrictions-"
                  "101777681.html",
    "CAIXIN2021B": "Caixin Global, European businesses want more clarity about power cuts as "
                   "outages persist, 14 October 2021. https://www.caixinglobal.com/2021-10-14/"
                   "european-businesses-want-more-clarity-about-power-cuts-as-outages-persist-"
                   "101786729.html",
    "CNBC2021": "E. Cheng, Why China's power crunch is such a big deal, CNBC, 30 September 2021. "
                "https://www.cnbc.com/2021/09/30/heres-how-big-a-deal-chinas-power-crunch-is-for-"
                "the-economy.html",
    "CHINADAILY2022": "China Daily, Sichuan cuts industrial power to support residents, "
                      "25 August 2022. https://govt.chinadaily.com.cn/s/202208/25/"
                      "WS63070ecd498ea274927a1c9a/sichuan-cuts-industrial-power-to-support-"
                      "residents.html",
    "CAIXIN2022": "Caixin Global, Southwest Chinese province extends factory power cuts, "
                  "22 August 2022. https://www.caixinglobal.com/2022-08-22/china-extends-power-"
                  "cuts-on-factories-in-southwest-china-101929524.html",
    "SOSE2026": "Reference implementation, benchmark and experiment protocol of this paper "
                "(sose package), released with the paper.",
}


def load_refs():
    txt = (ROOT / "references" / "refs_verified.md").read_text(encoding="utf-8")
    refs = {}
    for m in re.finditer(r"^- \*\*([A-Z0-9]+)\*\*: (.+)$", txt, re.M):
        refs[m.group(1)] = m.group(2).strip()
    refs.update(EXTRA_REFS)
    return refs


class Paper:
    def __init__(self):
        self.doc = Document(str(TEMPLATE))
        body = self.doc.element.body
        for el in list(body):
            if el.tag != qn("w:sectPr"):
                body.remove(el)
        self.refs = load_refs()
        self.order: list[str] = []
        self.eq_n = 0
        self.fig_n = 0
        self.tab_n = 0
        self.after_heading = True

    # ---------------------------------------------------------- citations
    def _cite(self, text):
        def rep(m):
            keys = [k.strip() for k in m.group(1).split(",")]
            nums = []
            for k in keys:
                if k not in self.refs:
                    raise KeyError(f"unknown reference {k}")
                if k not in self.order:
                    self.order.append(k)
                nums.append(self.order.index(k) + 1)
            nums = sorted(set(nums))
            parts, i = [], 0
            while i < len(nums):
                j = i
                while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                    j += 1
                parts.append(f"{nums[i]}–{nums[j]}" if j - i >= 2 else
                             ", ".join(str(x) for x in nums[i:j + 1]))
                i = j + 1
            return "[" + ", ".join(parts) + "]"
        return re.sub(r"\[([A-Z][A-Z0-9]+(?:\s*,\s*[A-Z][A-Z0-9]+)*)\]", rep, text)

    # ---------------------------------------------------------- blocks
    def title(self, t, authors, affils, abstract, keywords, corresponding=None):
        """authors: list of (display name, superscript, is_corresponding)."""
        d = self.doc
        d.add_paragraph(t, style="Title")
        p = d.add_paragraph(style="Author")
        for i, (name, sup, corr) in enumerate(authors):
            p.add_run(name)
            if sup:
                r = p.add_run(sup); r.font.superscript = True
            if corr and corresponding:
                self._footnote_ref(p, corresponding)
            if i < len(authors) - 2:
                p.add_run(", ")
            elif i == len(authors) - 2:
                p.add_run(" and ")
        for sup, a in affils:
            p = d.add_paragraph(style="Affiliation")
            if sup:
                r = p.add_run(sup); r.font.superscript = True
                p.add_run(" ")
            p.add_run(a)
        p = d.add_paragraph(style="Abstract")
        r = p.add_run("Abstract. "); r.bold = True
        add_rich(p, self._cite(abstract))
        p = d.add_paragraph(style="Keywords")
        r = p.add_run("Keywords. "); r.bold = True
        p.add_run(keywords)

    def _footnote_ref(self, paragraph, text):
        """Re-use the template's footnote id 1 for the corresponding author."""
        W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        part = None
        for rel in self.doc.part.rels.values():
            if rel.reltype.endswith("/footnotes"):
                part = rel.target_part
        root = part._element if hasattr(part, "_element") else etree.fromstring(part.blob)
        for fn in root.findall(f"{{{W}}}footnote"):
            if fn.get(f"{{{W}}}id") == "1":
                ts = fn.findall(f".//{{{W}}}t")
                ts[0].text = " " + text
                for extra in ts[1:]:
                    extra.text = ""
        if not hasattr(part, "_element"):
            part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                                        standalone=True)
        run = paragraph.add_run()
        rPr = etree.SubElement(run._r, qn("w:rPr"))
        st = etree.SubElement(rPr, qn("w:rStyle")); st.set(qn("w:val"), "FootnoteReference")
        ref = etree.SubElement(run._r, qn("w:footnoteReference")); ref.set(qn("w:id"), "1")

    def h1(self, t):
        self.doc.add_paragraph(t, style="Heading 1"); self.after_heading = True

    def h2(self, t):
        self.doc.add_paragraph(t, style="Heading 2"); self.after_heading = True

    def p(self, t):
        style = "NoindentNormal" if self.after_heading else "Normal"
        add_rich(self.doc.add_paragraph(style=style), self._cite(t))
        self.after_heading = False

    def bullets(self, items):
        for it in items:
            add_rich(self.doc.add_paragraph(style="Listbul"), self._cite(it))
        self.after_heading = True

    def eq(self, latex):
        self.eq_n += 1
        p = self.doc.add_paragraph(style="Equation")
        add_math(p, latex)
        p.add_run(f"\t({self.eq_n})")
        self.after_heading = True
        return self.eq_n

    def figure(self, path, caption, width_cm=12.0):
        self.fig_n += 1
        p = self.doc.add_paragraph(style="NoindentNormal")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        cap = self.doc.add_paragraph(style="CaptionLong" if len(caption) > 90 else "CaptionShort")
        r = cap.add_run(f"Figure {self.fig_n}. "); r.bold = True
        add_rich(cap, self._cite(caption))
        cap.paragraph_format.space_after = Pt(10)
        self.after_heading = True
        return self.fig_n

    def table(self, caption, rows, widths_cm=None, bold_rows=()):
        self.tab_n += 1
        cap = self.doc.add_paragraph(style="CaptionLong" if len(caption) > 90 else "CaptionShort")
        cap.paragraph_format.space_before = Pt(10)
        cap.paragraph_format.keep_with_next = True
        r = cap.add_run(f"Table {self.tab_n}. "); r.bold = True
        add_rich(cap, self._cite(caption))
        t = self.doc.add_table(rows=len(rows), cols=len(rows[0]))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        tblPr = t._tbl.tblPr
        lay = etree.SubElement(tblPr, qn("w:tblLayout")); lay.set(qn("w:type"), "fixed")
        t.autofit = False
        b = etree.SubElement(tblPr, qn("w:tblBorders"))
        for edge in ("top", "bottom"):
            el = etree.SubElement(b, qn(f"w:{edge}"))
            el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "6"); el.set(qn("w:color"), "000000")
        for i, row in enumerate(rows):
            for j, txt in enumerate(row):
                c = t.cell(i, j)
                c.paragraphs[0].style = self.doc.styles["Table"]
                c.paragraphs[0].paragraph_format.space_after = Pt(0)
                if i < len(rows) - 1:          # keep the whole table on one page
                    c.paragraphs[0].paragraph_format.keep_with_next = True
                add_rich(c.paragraphs[0], self._cite(str(txt)))
                if i == 0 or i in bold_rows:
                    for run in c.paragraphs[0].runs:
                        run.bold = True
                if i == 0:      # rule below header
                    tcPr = c._tc.get_or_add_tcPr()
                    bd = etree.SubElement(tcPr, qn("w:tcBorders"))
                    el = etree.SubElement(bd, qn("w:bottom"))
                    el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4")
                    el.set(qn("w:color"), "000000")
                if widths_cm:
                    c.width = Cm(widths_cm[j])
        if widths_cm:                       # grid columns, so Word honours the widths
            for j, wcm in enumerate(widths_cm):
                t.columns[j].width = Cm(wcm)
            tw = tblPr.find(qn("w:tblW"))
            if tw is None:
                tw = etree.SubElement(tblPr, qn("w:tblW"))
            tw.set(qn("w:w"), str(int(sum(widths_cm) / 2.54 * 1440))); tw.set(qn("w:type"), "dxa")
        sp = self.doc.add_paragraph(style="NoindentNormal")
        sp.paragraph_format.space_after = Pt(2)
        self.after_heading = True
        return self.tab_n

    def unnumbered(self, t):
        self.doc.add_paragraph(t, style="HeadingUnn1"); self.after_heading = True

    def references(self):
        self.unnumbered("References")
        for i, k in enumerate(self.order, 1):
            p = self.doc.add_paragraph(style="References")   # style numbers [n] itself
            add_rich(p, self.refs[k])

    def save(self, path):
        self.doc.save(str(path))
