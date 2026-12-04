# Beyond Failure Prevention: Reserve-Constrained Operating-Mode Planning for Smart Manufacturing under Compound Utility Disruptions

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24206878.svg)](https://doi.org/10.5281/zenodo.24206878)

This repository holds the code, data and manuscript for our DSIE 2026 paper (IOS Press, *Frontiers in Artificial Intelligence and Applications*).

**Authors:** Febin K Renu (corresponding author, febink@karunya.edu.in), Johann Shoni George, Rishi Jayanath A, Adwaith Sajikumar, G. Naveen Sundar and D. Narmadha.
Department of Computer Science and Engineering, Karunya Institute of Technology and Sciences, Coimbatore, India.

> Paper page: [febin-renu.vercel.app/research/beyond-failure-prevention](https://febin-renu.vercel.app/research/beyond-failure-prevention)  
> Part of the portfolio of [Febin K Renu](https://febin-renu.vercel.app).

## In short

Sometimes electricity, cooling, compressed air and material supply fail together, as in the 2021 Guangdong and 2022 Sichuan power cuts. A plant then has to choose which functions to keep running. It also has to stay able to stop its machines safely, and for injection-molding machines a controlled stop itself takes time, power and cooling.

We plan operating modes with a non-anticipative scenario-tree MILP. The MILP has timed purge and warm-up modes, coupled utilities, and a linear **safe-reachability reserve**: enough stored energy and chilled water to complete a safe stop from the current state if every supply were lost. We give assumptions under which the reserve is sufficient (Proposition 1). We check it in an independent simulator and compare the planner with seven baselines on a reproducible molding-plant benchmark.

## Repository layout

| Path | Content |
|---|---|
| `code/sose/` | Planner (scenario-tree MILP, HiGHS via SciPy), plant model, scenario generator, independent simulator, baseline policies |
| `code/experiments/` | Experiment scripts E0–E7, figure and table generation, and the pre-registered protocol with dated deviations (`protocol.md`) |
| `code/README.md` | Detailed code layout and reproduction commands |
| `results/` | Raw results of every run (CSV), summary tables, `numbers.json` (every number quoted in the paper) and figures |
| `results/archive_run2/`, `*_run1.csv`, `*_run2.csv` | Earlier complete runs, kept for transparency (see `protocol.md`) |
| `paper/` | Manuscript (`DSIE2026_paper.docx/.pdf`), the scripts that build it from `results/`, supplementary material S1 and the response to reviewer comments |
| `proposal/` | Research proposal (version 2) |
| `references/refs_verified.md` | Every cited work, with DOI/URL and what was checked |

## Reproduce

Requires Python 3.13. Versions are pinned in `code/requirements.txt`; the results were produced with SciPy 1.18.1, and other SciPy/HiGHS versions can give slightly different time-limited solutions.

```bash
cd code
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # use .venv/bin/python on Linux/macOS
.venv/Scripts/python experiments/run3.py                     # E2/E3, E4, E5 (several hours; SOSE_WORKERS sets parallelism)
.venv/Scripts/python experiments/e6_reserve_verification.py  # Proposition 1 check (minutes, no solver)
.venv/Scripts/python experiments/e7_solver_quality.py        # solution quality of the 2-s incumbents
.venv/Scripts/python experiments/make_figures.py             # all figures, tables and results/numbers.json
```

The full list of experiments and their run times is in `code/README.md`.

To rebuild the manuscript, first put the IOS Press Word template (`dsie_paper_format.docx`, from the DSIE 2026 author instructions) in the repository root. The template is not redistributed here. Then run:

```bash
cd paper
../code/.venv/Scripts/python build_paper.py   # needs Microsoft Word on Windows for the PDF export
```

Every number in the paper is read from `results/numbers.json`; none is typed by hand.

## Status of the benchmark values

The plant parameters are illustrative engineering values of realistic magnitude, not measurements from a specific factory. Supplementary material S1 (`paper/Supplement_S1.md`) lists every equation, parameter, objective weight, hazard rate and random seed.

## Licence

- **Source code** (`code/` and every `*.py` file): MIT License, see [`LICENSE`](LICENSE).
- **Data, figures, manuscript, supplement, proposal and documentation**: Creative Commons Attribution 4.0 International, see [`LICENSE-CC-BY-4.0.md`](LICENSE-CC-BY-4.0.md).

## Citation

GitHub's "Cite this repository" button and [`CITATION.cff`](CITATION.cff) give the citation for this repository. Every release is archived on Zenodo:

- version 1.0 (the version used in the paper): [doi:10.5281/zenodo.24206879](https://doi.org/10.5281/zenodo.24206879)
- all versions: [doi:10.5281/zenodo.24206878](https://doi.org/10.5281/zenodo.24206878)
