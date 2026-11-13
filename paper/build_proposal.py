"""Build proposal/DSIE2026_Proposal_v2.docx from the Markdown source."""
from pathlib import Path

from docx import Document
from docx.shared import Cm, Pt

from docx_utils import md_to_docx

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "proposal" / "DSIE2026_Proposal_v2.md").read_text(encoding="utf-8")
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for side in ("left_margin", "right_margin"):
    setattr(sec, side, Cm(2.2))
sec.top_margin = sec.bottom_margin = Cm(2.0)
normal = doc.styles["Normal"]
normal.font.name = "Calibri"; normal.font.size = Pt(10.5)
for h, sz in (("Heading 1", 14), ("Heading 2", 12), ("Heading 3", 11)):
    doc.styles[h].font.size = Pt(sz)
lines = src.splitlines()
title = lines[0].lstrip("# ").strip()
doc.add_paragraph(title, style="Title")
md_to_docx(doc, "\n".join(lines[1:]), styles={"h1": "Heading 1", "h2": "Heading 1",
                                                "h3": "Heading 2"})
out = ROOT / "proposal" / "DSIE2026_Proposal_v2.docx"
cp = doc.core_properties
cp.title = title
cp.author = "Febin K Renu, Johann Shoni George, Rishi Jayanath A, Adwaith Sajikumar, G. Naveen Sundar, D. Narmadha"
cp.last_modified_by = "Febin K Renu"
cp.comments = ""
cp.subject = "DSIE 2026 research proposal"
doc.save(out)
print("saved", out)
