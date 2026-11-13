# Experimental protocol (frozen before final runs — 2026-11-13)

This file fixes the design of the final experiments **before** they are run, so
that results cannot steer the choice of metrics, baselines or scenario sets.
Any deviation made later must be listed under "Deviations" at the bottom with a
reason.

## Benchmark
- Plant: `sose/plant.py` defaults (4 injection-molding machines in families A/B,
  assembly, vision QC, chiller + 60 kWh_th tank, compressor + receiver,
  120 kWh / 100 kW UPS, 150 kW genset). All parameters are illustrative.
- Horizon: 96 steps of 15 min (24 h).
- Truth scenarios: `sample_truth(seed, 136, regime)` for regimes
  `nominal`, `severe`, `correlated`; seeds 1000–1029 for each regime
  (30 × 3 = 90 test scenarios). Planners always use the `nominal` hazard model
  (BELIEF) → `severe` and `correlated` are out-of-sample for the planners.

## Policies
B1 No adaptation · B2 Priority rules (myopic, multi-resource) ·
B3 Power-only planner · B4 Final-state planner (no timed transitions, no reserves) ·
B5 Deterministic expected-value planner · **P Proposed** · C Clairvoyant (perfect forecast, upper reference).
MILP planners: H = 16 steps, K = 6 sampled branches + 1 stress branch (p = 0.05),
re-plan every R = 4 steps and on any observed change or trip,
HiGHS (via SciPy) 2 s time limit and 2 % relative gap per re-plan, incumbent used.

## Ablations (all on the same 90 scenarios)
Full P; − reserves; − timed transitions; − utility coupling; − alternative modes
(run/stop only); − scenario tree (deterministic).

## Metrics (per scenario, computed by the simulator, never by the planner)
Primary:
1. **Safety violations** = number of uncontrolled stops of hot machines (trips) + blackout steps.
2. **Priority fill rate** fillA = 1 − (family-A backlog at 24 h)/(24 h family-A demand).
Secondary: fillB, mean family-A backlog, resilience-curve area of family A
(mean of min(1, output/demand)), non-essential shed steps, diesel use, switches,
minimum reserve margin, re-plans, solve time.

## Hypotheses and tests
- H2: P has fewer safety violations than B4 (final-state). Test: paired one-sided
  Wilcoxon signed-rank on per-scenario violations, all 90 scenarios; also report
  the fillA/fillB cost.
- H3: P has lower worst-decile family-A shortfall than B5 on out-of-sample
  regimes (severe + correlated, 60 scenarios). Test: compare the mean of the
  worst 10 % of (1 − fillA); bootstrap 95 % CI (10 000 resamples) of the
  difference; paired Wilcoxon on (1 − fillA).
- H4: the safety benefit of P over B4 increases with coupling strength
  (κ_w ∈ {0, 0.3, 0.6}) and with the transition duration (dP ∈ {1, 2, 3}). Test:
  report violations per sweep value with bootstrap CIs (30 severe scenarios).
- The compound gap (E1) is reported descriptively, not as a hypothesis.
- Effect sizes: matched-pairs rank-biserial correlation. α = 0.05; Holm
  correction across the comparisons P vs {B1..B5}.

## Reporting rule
All hypotheses are reported whether supported or not. A failed hypothesis is
stated as such in the paper.

## Deviations
(none yet)
- 2026-11-13, before any E2/E3 result was inspected: (1) `w_hvac` lowered from
  3.0 to 0.3 per step because the illustrative E0 run showed that the original
  value made the planners keep non-essential HVAC on at the expense of
  secondary production, inverting the declared priority order F2 > F4.
  (2) The safe-reachability reserve was refined from "full purge energy for
  every hot or purging machine" to "remaining energy to reach the safe state"
  (purging machines only need their remaining purge steps); the simulator's
  readiness metric uses the same definition and is evaluated only while
  external supply is present. The partial E2 run started before these fixes
  was discarded.
- 2026-11-13, AFTER the first complete E2/E3 run (post-hoc, disclosed). Diagnosing
  the proposed planner's residual trips (all of them cooling trips with a
  faulted chiller) revealed three implementation defects relative to the
  formulation stated in the paper, which were corrected:
  (a) the chilled-water reserve omitted the tank's standing loss during the
      purge, so a tank held exactly at the reserve ran dry in the last purge
      step; the per-step purge cooling now includes Q_loss;
  (b) machines in warm-up were not covered by the reserve, although a warm-up
      commits the machine to becoming hot; HEAT machines now need the same
      reserve as hot machines (simulator readiness metric updated alike);
  (c) reserve and unserved-energy slacks were weighted by node probability, so
      the reserve held only in expectation; they are now penalised per node
      (M_reserve 1e5, M_unserved 1e6), as the formulation requires, and the
      relative MIP gap was tightened from 2 % to 1e-4 because the large
      penalties otherwise inflate the gap tolerance (solver effort remains
      bounded by the unchanged 2-s time limit).
  Because (c) changes every MILP planner, ALL 900 E2/E3 tasks were re-run on the
  identical 90 scenarios. First-run results are kept in
  results/e2_e3_raw_run1.csv and summarised in the paper. The E4 sweep, which
  had started with the defective planner, was stopped and restarted.
  Note: time-limited MILP solves make results slightly dependent on machine
  load; a node-limited configuration gave the same safety outcomes on the
  eight diagnostic scenarios but was 4x slower.
- 2026-11-13, AFTER the second complete E2/E3 run (post-hoc, disclosed; run 3).
  Prompted by an external review that asked for a formal sufficiency statement
  for the reserve, the single remaining trip of the proposed planner (severe
  regime, seed 1004) was replayed. Cause: during a total outage (grid and
  genset unavailable) the planner started a warm-up on battery power. The
  reserve covered only the purge that follows a warm-up, not the remaining
  heating energy of the (uninterruptible) warm-up itself; the machine became
  hot with too little stored energy left to purge it and tripped. Writing out
  the proof of the sufficiency proposition exposed the same gap plus a second
  one. Corrections:
  (d) the battery reserve now includes the remaining warm-up energy
      (remaining heat steps x P_heat x DT / eta) of every machine in warm-up,
      and the chilled-water reserve the tank's standing loss over those steps;
  (e) Assumption A4: the base safety-load autonomy covered by the reserve is
      t_s* = max(t_s, (dH + dP) x DT), so the safety load outlasts the longest
      safe-stop sequence (warm-up just started, then purge); with the nominal
      data t_s* = 1.25 h instead of 1.0 h.
  The simulator's readiness metric uses the corrected requirement, and new
  metrics are logged (reserve-deficit steps and magnitude, per-solve MIP gap,
  solves at the time limit, re-plans with a positive root reserve slack).
  A robust worst-case baseline B6 (deterministic plan against the stress
  branch only, with reserves and timed transitions) was added at the
  reviewer's request; it is an addition, not a pre-registered comparison.
  ALL E2/E3 tasks (now 990) and the E4 sweeps of P were re-run on the identical
  scenarios (experiments/run3.py). Run 2 is kept in results/e2_e3_raw_run2.csv
  and results/e4_sensitivity_raw_run2.csv. New experiment E5 (not
  pre-registered): safety-load autonomy t_s in {0.5 h without A4, 1.25 h,
  2 h, 3 h} for P on the 30 severe scenarios.
  Execution note (same day): run 3 was first started by mistake with a SciPy
  1.16 / HiGHS environment instead of the pinned one (SciPy 1.18.1); it was
  stopped after 420 of 990 tasks and restarted from scratch in the pinned
  environment. The partial run is kept as
  results/e2_e3_raw_run3_scipy1.16_partial.csv (cross-version check only, not
  used for any reported number).
  Execution notes (2026-11-13/14): the background runs were stopped twice by
  the host because memory was low; they were resumed from the saved CSVs with
  3 workers (E2/E3 had completed; E4 and E5 resumed). The resume logic in
  sose/runner.py failed to recognise saved sweep rows under pandas 3 (NaN
  overrides were no longer converted to the string "nan"); it was fixed
  before any duplicate row was written.
  Finding (not fixed, reported in the paper): the reserve is soft
  (M_reserve = 1e5 per kWh). In the E4 sweep with one-step purges (dP = 1),
  P accepted a small chilled-water deficit on 2 of 180 sweep days (at most
  2.25 kWh, while supply was present); on one of them (seed 1011, severe) a
  warm-up was started with 2.0 kWh in the tank against a requirement of
  2.25 kWh during a chiller fault, and the machine tripped when the tank ran
  empty. The argument that no machine decision is traded against production
  only holds for deficits of a whole machine's requirement; a hard machine
  part of the reserve is left as future work.
