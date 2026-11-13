"""Assemble the DSIE 2026 manuscript (IOS Press template) from the static sections,
results/numbers.json and results/figures. Run after experiments/make_figures.py."""
import json
import subprocess
from pathlib import Path

from paper_builder import Paper
import sections_static as S
import sections_results as R

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
FIG = RES / "figures"
OUT = ROOT / "paper" / "DSIE2026_paper.docx"

N = json.loads((RES / "numbers.json").read_text())

P = Paper()
P.title(S.TITLE, S.AUTHORS, S.AFFILS, R.abstract(N), S.KEYWORDS, S.CORRESPONDING)
S.intro(P)
S.related(P)
S.formulation(P, FIG / "fig1_concept.png", R.CAP_FIG1)
S.setup(P, N)
R.results(P, N, FIG)
R.discussion(P, N)
R.conclusion(P, N)
P.references()
# document properties (the template carries its own author and a placeholder title)
cp = P.doc.core_properties
cp.title = S.TITLE
cp.author = "Febin K Renu, Johann Shoni George, Rishi Jayanath A, Adwaith Sajikumar, G. Naveen Sundar, D. Narmadha"
cp.last_modified_by = "Febin K Renu"
cp.keywords = S.KEYWORDS
cp.subject = "DSIE 2026"
cp.comments = ""
cp.revision = 1
P.save(OUT)
print("saved", OUT, "| references:", len(P.order), "| figures:", P.fig_n, "| tables:", P.tab_n,
      "| equations:", P.eq_n)

# PDF via Word (fonts embedded) and page count
ps = (f'$w = New-Object -ComObject Word.Application; $w.Visible = $false; '
      f'$d = $w.Documents.Open("{OUT}", $false, $true); '
      f'$d.SaveAs([ref]"{OUT.with_suffix(".pdf")}", [ref]17); '
      f'$n = $d.ComputeStatistics(2); $d.Close([ref]0); $w.Quit(); "pages: $n"')
print(subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                     text=True).stdout.strip())
