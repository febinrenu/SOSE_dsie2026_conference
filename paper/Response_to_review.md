# Response to the review — DSIE 2026 paper (revised version, 10 pages)

Review: "Strict journal-style peer review", score 6.4/10, major revision.
Revised files: `paper/DSIE2026_paper.docx` and `.pdf`. All numbers are regenerated from
`results/numbers.json` by `code/experiments/make_figures.py`. Deviations from the
pre-registered protocol are dated in `code/experiments/protocol.md`.

---

## P0 — must fix

**1. Formal safe-reachability property.**
Section 3.3 now defines the reserve:
- Eqs. (3)–(4): the remaining purge and warm-up terms.
- Eq. (5): the battery reserve. Eq. (6): the cooling reserve.
- Four assumptions: A1 (UPS power rating), A2 (what a stop needs), A3 (commands execute as modelled) and A4 (the autonomy covers the longest stop sequence).
- Proposition 1 (sufficiency) with a proof sketch, and a remark on what the proposition does not cover.

The proposition is checked numerically with a new experiment, E6 (Section 5.1):
- **States that meet the reserve:** 12,031 random states, followed by total or partial loss of supply. The safe-stop law gave 0 trips and 0 safety-load outages.
- **States with a deficit:** 83.5 % of 5,896 failed, so the reserve is close to tight.
- **States that met the old reserve but not (5):** all 2,071 failed.
- **Hand-calculated cases:** 7 of 7 reproduced, which checks the simulator's bookkeeping.

**2. Hard vs. soft constraints; scope of safety.**
Section 3.1 separates three notions of safety:
- transition safety (every machine can complete a controlled stop);
- safety-service continuity (the safety base load stays supplied);
- plant safety, which stays with certified protection.

Section 3.3 states the limits: Proposition 1 does not cover execution faults or time beyond the autonomy, and the reserve is not recursively feasible in long outages.

Section 3.4 now states plainly that the reserve is **soft**. A deficit much smaller than one machine's requirement can be cheaper than lost output. This showed up in the sensitivity sweep: on 2 of 180 days, both with one-step purges, P accepted a chilled-water deficit while supply was present, and one of those days ended in a trip. Section 5.3, the abstract and the protocol all report it. A hard machine part of the reserve is named as future work. An earlier sentence claimed that no machine decision is ever traded against production; it was wrong and has been removed.

**3. Time-dependent validation of the reserve.**
- **New metric:** "deficit steps" counts the steps with grid or genset available in which storage was below (5)–(6). It is reported in Table 3. P had 0 such steps; B4 had 34.1 per day.
- **Figure 2:** now plots the required reserve over time for B4 and P.

**4. Warm-up accounting (Issue C).**
The reserve now includes the remaining heating energy of every commanded warm-up. A4 raises the autonomy to cover the longest stop sequence, so 1 h becomes 1.25 h. The single trip left in run 2 was traced to exactly this case: a warm-up started on battery power. All E2–E5 experiments were re-run. Deviation 4 in the protocol records the change, and Section 6 summarises the development history:
- P's trip days were 13.3 % in run 1, 1.1 % in run 2 and 0.0 % in the final run.

**5. Stronger novelty comparison.**
Table 1 positions the paper against six strands on five criteria:
- the strands: resilience capacity, essential functions, energy-flexible scheduling, scheduling under uncertainty, microgrids and energy hubs, and safety filters and invariance;
- the criteria: manufacturing, coupled utilities with storage, non-anticipative uncertainty, timed transitions, and a guaranteed safe-stop path.

The text names the closest related idea, a safety filter's backup plan.

## P1 — should fix

| Request | What was done |
|---|---|
| Robust / safety-aware baseline | B6, a robust worst-case planner with the reserve, added and disclosed as not pre-registered. Result: 0 trips, but only 88.4 % / 39.3 % of demand met; in 25 of 8,509 re-plans it found no solution within 2 s. |
| Separate safety metrics | Table 3 reports trips per day, days with a trip, days with a safety-load outage and deficit steps separately. The pre-registered combined count is still reported in the text. |
| Pareto analysis | Figure 3b plots priority fill against secondary fill, with Pareto-efficient policies marked. |
| Holm-adjusted p for all comparisons | Holm adjustment is applied within every family of tests, ablations included. The "alternative modes" ablation (unadjusted p = 0.040 before) is now p = 0.062, and the paper says it is not significant. |
| Per-regime results | Figure 3a shows trips per day by regime, with bootstrap CIs. `results/table_e2_by_regime.csv` has every metric by regime. |
| Autonomy (t_s) sweep | New E5 (Figure 3c): from 1.25 h to 3 h, fills change by at most 0.006. The single remaining outage day is a 10.75-hour total loss of supply. At 0.5 h (violating A4) trips appear on 3 % of days. Conclusion: A4 is the binding requirement. |
| MIP gap / solution quality | The reported gap is 16 % on average, and 92 % of solves stop at the 2-s limit. New E7 re-solved 60 recorded problems for up to 60 s (98 % then proven optimal). The 2-s solution was within 0.05 % of the best in the median but more than 33 % above it in a tenth of the problems; machine decisions agreed with the 60-s solution in 93 %. The paper recommends a longer limit or warm starts in practice. |
| Simulator validation by hand | 7 hand-calculated cases (`results/e6_hand_checks.csv`). |
| Defect diagnostic | The deficit-steps metric, the reserve margin in every trace, and a replay of every unexpected trip (see items 4 and 2). |

**How the final numbers changed the claims:**
- **H2 supported:** trips fell from 1.34 per day (B4) to 0 (P), Holm-adjusted p < 0.0001.
- **Cost in priority output not significant:** P's 0.6 % lower priority fill than B4 has p = 0.056. It is no longer described as a cost.
- **B2's lower secondary fill not significant either:** p = 0.079, and the paper says so.
- **H3 supported:** the bootstrap CI of the worst-decile difference is [−0.080, −0.026].
- **H4 only weakly supported:** P's advantage over B4 is the same at κ = 0 and κ = 0.3, so the text says it "does not shrink", not that it grows.

## P2 — minor

- **Notation:** unified. The long equations are split into one-line forms and renumbered (1)–(7).
- **Figures:**
  - Figure 2: required reserve and safety-load outage ticks added.
  - Figure 3: rebuilt as three panels with grayscale-safe markers.
- **Reference dated 2027:** removed while trimming. ISO/IEC 9837:2026 (June 2026) has been verified.
- **Reproducibility:** code, scenarios, raw results of all runs, the protocol and the scripts are public at https://github.com/febinrenu/SOSE_dsie2026_conference and archived on Zenodo (doi:10.5281/zenodo.24206879), which the paper cites.
- **Supervisory architecture:** the Section 6 paragraph places the planner in a supervisory layer, with an independent check of (5)–(6) authorising transitions. PLCs with certified interlocks execute them; the planner does not replace them.
- **Abstract:** now states the B2 trade-off, the effect of autonomy below the stop sequence and the soft-reserve finding. Overclaims have been removed.

## Not done (journal scale), listed as limitations

- Three benchmark plants from different sectors (one plant only).
- 300 scenarios per regime (30 per regime were run).
- A commercial MILP solver (HiGHS only).
- 128-machine scaling. Identical machines are aggregated, so model size is the same from 4 to 32 machines; the scenario tree is the bottleneck.
- A hard machine part of the reserve (left as future work).
- Industrial validation of parameters.

---

# Round 2 — response to the updated review (score 7.6/10)

Only edits that needed no new experiments were made; every number is unchanged. The paper is still 10 pages. New file: `paper/Supplement_S1.md`.

## Top five priorities

1. **Physical assumptions of Proposition 1 (3.1, 3.2).** Done. (A1) now also requires that the tank, pumps and distribution deliver $\sum_f N_f Q^u$ (24 kW thermal here) at supply temperature. It also states that pump power is included in $P^u$ and $P^0$, that $e^C$ counts only usable chilled water, and that $\eta$ is constant. The proof sketch now says that neither the UPS rating nor the cooling delivery rate binds.
2. **Zero-event statistics (4.1).** Done.
   - The degenerate bootstrap CI [0, 0] is gone. The text now reads: "No trip was observed for P in 90 days (one-sided 95 % Poisson upper bound 0.033 trips per day, 0.10 within each regime of 30 days)".
   - The abstract, the B2 and B6 sentences, the ablation sentence and the conclusion all say "no observed trip" rather than "0.000 per day".
3. **Slack penalty and tree size (3.5).** Explained, not reformulated. The paper now says why slacks are charged per node (so a low-probability branch cannot hide a deficit). It concedes that the total penalty therefore depends on how the tree branches, and that penalising the largest normalised violation would avoid this. Testing that version needs re-runs, which we did not do.
4. **Open vs. reproducible (5).** Done. The benchmark is described as reproducible, and code, scenarios, raw results, the protocol, supplement S1 and all scripts are now public at https://github.com/febinrenu/SOSE_dsie2026_conference; the paper's reproducibility statement cites the Zenodo archive. Release v1.0 is archived on Zenodo as doi:10.5281/zenodo.24206879, and the paper cites it.
5. **Equations, weights and tree details (3.6, 7.1, 7.3).** Done.
   - **Table 2** gets an "Objective" row: backlog weights, reserve deficit 10⁵ per kWh, unserved load 10⁶ per kWh, switching, grid and diesel costs.
   - **Section 3.2** shows the battery and chilled-water balances, states that the COP is exogenous so (2) is linear, and describes the tree: K = 6 continuations of probability 0.95/K each, a 3-h total-loss stress branch with probability 0.05, rebuilt at every re-plan.
   - **Supplement S1** holds the rest: a notation table, all unit, power, storage, gating and order-book equations, the full objective with terminal and CVaR terms, every parameter, the initial state, the hazard model of each regime, the seeds, how the tree is built, the re-planning rule, the solver settings and the software versions.

## Other points

| Review point | Change |
|---|---|
| 3.3 "close to tight" not supported | Now: "violations were strongly associated with failure, although some violating states could still be stopped safely (the condition is sufficient, not necessary)". The boundary-search experiment was **not run** (it needs new runs). |
| 3.4 Standing-loss treatment | The text explains that the tank loses $Q^\ell\Delta$ per step, and that charging it per remaining machine-step over-counts it because a stop lasts no longer than its longest machine sequence. |
| 4.2 Composite metric | Kept only as a secondary pre-registered endpoint, "because it adds events to durations". The main claims use trips, days with a trip, days with an outage and deficit steps. |
| 4.3 B6 definition and fairness | B6 plans against the stress branch alone, with P's objective, weights and reserve but without CVaR (S1.9 defines the stress branch). |
| 4.4 Out-of-sample protocol | Section 4 now says H3 compares P with the pre-registered comparator B5 on the mean priority shortfall of the worst 10 % of the 60 out-of-sample days (severe and correlated), with a paired bootstrap CI, as a single test. |
| 4.5 Proof vs. verification | Section 5.1 now says "This checks the implementation; it does not replace the proof". The abstract says "found no counterexample in 12,031 sampled states". |
| 6.2 Difference from safety filters | Related Work now says that a safety filter optimises a backup trajectory online for continuous dynamics. The reserve instead bounds in closed form the storage needed for the worst-case stop of a discrete timed mode graph, linearly in mode counts, so it adds two constraints per node of a scenario-tree MILP. |
| 7.2 Is the chiller model linear? | The text now states that the availabilities are exogenous at each node. |
| 7.4 Solver timeout | Section 3.4: if no incumbent is found, the priority rule B2 acts for that step. P never needed this; B6 did in 25 of 8,509 re-plans. |
| Introduction gap | Added: "Static feasibility checks assess a configuration, not what it costs to leave it." |
| 11 Strategic message | The Discussion now says that P is not the safest or most productive policy. It offers a more productive operating point than conservative rules, and a safe one compared with transition-ignorant planners. |

**Removed to stay within 10 pages:**
- the development-history paragraph (still in `protocol.md`);
- the model-size remark (now in S1);
- the clairvoyant-bound sentence;
- the separate fill numbers of B4 and B2 on the Figure 2 day.

## Not done in round 2 (they need new runs or more space)

- Boundary-search tightness experiment (3.3).
- A max-normalised slack formulation, or a test of how sensitive results are to the tree (3.5).
- Expanding Table 1 to 10–15 individual papers (6.1); no space within 10 pages.
- Extra simulator-validation tables (4.5): coverage of configurations, deficit distributions, peak discharge.
