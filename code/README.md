# SOSE — reserve-constrained operating-mode planning (DSIE 2026 reference code)

Reference implementation for *Beyond Failure Prevention: Reserve-Constrained
Operating-Mode Planning for Smart Manufacturing under Compound Utility
Disruptions*.

## Layout

| Path | Content |
|---|---|
| `sose/plant.py` | Benchmark plant parameters (illustrative values, documented units) |
| `sose/scenarios.py` | Announced + surprise compound-disruption generator; planner belief sampling |
| `sose/model.py` | Node-based scenario-tree MILP (HiGHS via SciPy) with timed transitions and safe-reachability reserves |
| `sose/simulator.py` | Independent ground-truth simulator with protective shedding (counts trips) |
| `sose/policies.py` | B1 no adaptation, B2 priority rules, MILP planners B3/B4/B5/P/C, ablations |
| `sose/runner.py` | Parallel experiment runner |
| `experiments/protocol.md` | Pre-registered protocol (+ documented deviations) |
| `experiments/e0_counterexample.py` | Illustrative episode (Fig. 2) |
| `experiments/e1_envelope.py` | Static envelope and compound gap (Fig. 3) |
| `experiments/e2_e3_policies_ablation.py` | Policy comparison and ablations (90 scenarios) |
| `experiments/e4_sensitivity.py` | Sensitivity sweeps and solver scalability |
| `experiments/run3.py` | Final run (protocol deviation 4): E2/E3 with all 11 policies, E4 sweeps of P, E5 autonomy sweep |
| `experiments/e6_reserve_verification.py` | Numerical check of Proposition 1 (reserve sufficiency) and hand-calculated simulator cases |
| `experiments/e7_solver_quality.py` | Quality of the 2-s incumbents (re-solves recorded problems for 10 s and 60 s) |
| `experiments/make_figures.py` | Regenerates all figures, tables and `results/numbers.json` |

## Reproduce

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # Windows; use .venv/bin on Linux/macOS
.venv/Scripts/python experiments/e0_counterexample.py
.venv/Scripts/python experiments/e1_envelope.py
.venv/Scripts/python experiments/e4_sensitivity.py            # B2/B4 sweeps + scalability
.venv/Scripts/python experiments/run3.py                      # E2/E3, E4 (P), E5; ~3.5 h with 5 workers
.venv/Scripts/python experiments/e6_reserve_verification.py   # ~5 min, no solver
.venv/Scripts/python experiments/e7_solver_quality.py         # ~35 min; re-solves run in parallel (SOSE_WORKERS, default 3) and are saved after each problem
.venv/Scripts/python experiments/make_figures.py
```

All random draws are seeded (truth scenarios use seeds 1000–1029 for each regime).
MILP re-plans use a 2-s time limit, so solve times depend on hardware;
on much slower machines, raise `PlanConfig.time_limit` so that the solver
still returns the same incumbents.

Environment variables: `SOSE_WORKERS` (parallel workers), `SOSE_RESUME=1` (default;
skip tasks already in the output CSV). Use the pinned versions in `requirements.txt`:
HiGHS is bundled with SciPy, and a different SciPy changes time-limited incumbents
(`results/e2_e3_raw_run3_scipy1.16_partial.csv` is an interrupted run with SciPy 1.16,
kept as a cross-version check).

Earlier runs: `results/e2_e3_raw_run1.csv` (three reserve defects) and
`results/e2_e3_raw_run2.csv` (warm-up energy and autonomy A4 missing); see
`experiments/protocol.md`, deviations 3 and 4.

## Notes and limitations

- Parameters are illustrative, not measured; see the ±30 % sensitivity runs.
- The simulator applies protective shedding in a fixed priority order; a trip
  (uncontrolled stop of a hot or purging machine) is the safety metric.
- The deterministic baseline (B5) plans on the expected value of the same
  sampled scenarios that the tree planner uses.
