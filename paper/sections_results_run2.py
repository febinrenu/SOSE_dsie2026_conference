"""Result-dependent sections. Every number comes from results/numbers.json (N)."""

CAP_FIG1 = ("(a) Resource dependencies of the benchmark plant: chiller and compressor are "
            "electrical loads, and the chiller's efficiency depends on make-up water. (b) Timed "
            "mode graph of a molding machine; dotted arcs are uncontrolled transitions (trips).")

ORDER = ["B1", "B2", "B3", "B4", "B5", "P", "C"]
NAME = {"B1": "B1 No adaptation", "B2": "B2 Priority rules", "B3": "B3 Power-only",
        "B4": "B4 Final-state", "B5": "B5 Deterministic", "P": "P Proposed",
        "C": "C Clairvoyant"}


def pct(x, d=1):
    return f"{100 * x:.{d}f} %"


def pv(p):
    if p < 1e-4:
        return "p < 0.0001"
    return f"p = {p:.3f}" if p < 0.1 else f"p = {p:.2f}"


def e2(N, k, col):
    return N["e2"][k][col]


def abstract(N):
    t = N["tests"]
    P, B4, B2 = N["e2"]["P"], N["e2"]["B4"], N["e2"]["B2"]
    return (
        "When electricity, cooling water, compressed air and material supply are disrupted "
        "together, as in the 2021 Guangdong and 2022 Sichuan industrial power cuts, a smart "
        "plant must decide which functions to keep and must also remain able to stop its "
        "machines safely. For thermal process equipment such as injection-molding machines, a "
        "controlled stop itself takes time and consumes power and cooling. We formulate "
        "operating-mode planning under compound utility disruptions as a non-anticipative "
        "scenario-tree mixed-integer program with timed purge and warm-up modes, coupled "
        "utilities and a safe-reachability reserve: stored energy and chilled water must at "
        "every step cover the remaining resources needed to bring every hot or warming machine "
        "to a safe state. On an open benchmark of a light-industry molding plant with 90 "
        "simulated days and an independent ground-truth simulator, the proposed planner "
        f"reduced uncontrolled machine trips from {B4['trips']:.2f} to {P['trips']:.3f} per day "
        f"relative to a final-state planner ({pv(t['B4']['trips2']['p'])}), kept "
        f"{pct(P['fillA'])} of priority demand and {pct(P['fillB'])} of secondary demand, and "
        "each modelled ingredient contributed in ablations. A conservative priority rule had "
        f"no trips and served more priority demand ({pct(B2['fillA'])}) but "
        f"sacrificed secondary output ({pct(B2['fillB'])}); the reserve horizon emerged as an "
        "explicit design trade-off between output and safety-load autonomy.")


def results(P, N, FIG):
    t = N["tests"]
    P.h1("Results")
    # ---------------------------------------------------------------- E0
    e0 = N["e0"]
    P.h2("Illustrative Episode")
    P.p("Figure 2 shows one day with an announced 50 % rationing cap, a low diesel stock and a "
        "surprise three-hour outage during which the genset fails to start. To expose the "
        "mechanism, the outage is placed at the moment of lowest readiness of the final-state "
        "planner in an otherwise identical day without outage; random outage times are "
        "evaluated in Section 5.3. The final-state planner uses the UPS to bridge the rationing "
        "cap; its stored energy repeatedly falls below what a safe stop of its hot machines "
        f"needs (by up to {abs(e0['B4']['min_reserve_margin']):.0f} kWh), and the outage ends "
        f"in {int(e0['B4']['trips'])} uncontrolled stop{'s' if e0['B4']['trips'] != 1 else ''}. "
        "The proposed planner holds its reserve whenever external supply is present (minimum "
        f"margin {max(0.0, e0['P']['min_reserve_margin']):.0f} kWh), purges all machines in time and has "
        f"{int(e0['P']['trips'])} trips. On this day the safety is expensive: it delivers "
        f"{pct(e0['P']['fillA'])} of priority demand against {pct(e0['B4']['fillA'])} for the "
        f"final-state planner and {pct(e0['B2']['fillA'])} for the rule-based policy.")
    P.figure(FIG / "fig2_episode.png", width_cm=10.8, caption=
             "Illustrative episode. Top: grid cap. Middle: UPS energy (lines) and the energy "
             "required to bring all hot or warming machines to a safe state (dash-dot); the "
             "cross marks an uncontrolled stop. Bottom: number of hot machines.")
    # ---------------------------------------------------------------- E1
    g = {(r["kappa"], r["function"]): r for r in N["e1"]}
    P.h2("Static Envelope")
    P.p("A natural first check is the steady-state safe operating envelope: the combinations "
        "of sustained electric supply and make-up water under which the essential functions "
        "can be served. Assessing each resource separately misclassifies only "
        f"{g[(0.3, 'F1')]['gap_pct_of_single']:.1f} % (F1) and "
        f"{g[(0.3, 'F1+F2')]['gap_pct_of_single']:.1f} % (F1 + F2) of the region it declares "
        f"feasible at κ = 0.3, rising to {g[(0.6, 'F1+F2')]['gap_pct_of_single']:.1f} % at "
        "κ = 0.6, and nothing without the COP-water coupling (κ = 0). For this plant the "
        "static compound gap is therefore small. As the next sections show, the risk lies "
        "mainly in the transient path: in timing, stored energy and transitions.")
    # ---------------------------------------------------------------- E2
    P.h2("Policy Comparison")
    rows = [["Policy", "Trips per day", "Days with trip", "Days with safety-load outage",
             "Fill A", "Fill B", "Re-plan (s) mean/max"]]
    for k in ORDER:
        r = N["e2"][k]
        sol = (f"{r['solve_mean']:.1f} / {r['solve_max']:.1f}"
               if r.get("solve_mean") == r.get("solve_mean") and r.get("solve_mean") else "–")
        rows.append([NAME[k], f"{r['trips']:.3f}",
                     f"{r['days_trip_pct']:.1f} %", f"{r['days_blackout_pct']:.1f} %",
                     f"{r['fillA']:.3f}", f"{r['fillB']:.3f}", sol])
    P.table("Results over 90 simulated days (30 per regime). Trips are uncontrolled stops of "
            "hot machines; safety-load outage days are days on which the safety base load "
            "(controls, ventilation, emergency lighting) could not be supplied. Fill is the "
            "share of the day's demand delivered. Re-plan time: mean / maximum.", rows,
            widths_cm=[3.3, 1.5, 1.4, 1.9, 1.1, 1.1, 1.9], bold_rows=(6,))
    Pp, B4, B2, B5, B3, C, B1 = (N["e2"][k] for k in ("P", "B4", "B2", "B5", "B3", "C", "B1"))
    P.p("Table 2 and Figure 3 summarise the comparison. Planners that optimise production "
        "without the safe-stop path are unsafe: the final-state planner (B4) trips machines on "
        f"{B4['days_trip_pct']:.0f} % of days, the deterministic planner (B5) on "
        f"{B5['days_trip_pct']:.0f} % and the power-only planner (B3) on "
        f"{B3['days_trip_pct']:.0f} %; keeping everything running (B1) trips on "
        f"{B1['days_trip_pct']:.0f} %. The proposed planner had a single trip in 90 days "
        f"({Pp['trips']:.3f} per day, 95 % CI [{Pp['trips_lo']:.2f}, {Pp['trips_hi']:.2f}], "
        f"versus {B4['trips']:.2f} [{B4['trips_lo']:.2f}, {B4['trips_hi']:.2f}] for B4), "
        "significantly fewer than every optimising baseline "
        f"({pv(t['B4']['trips2']['p'])} against B4, rank-biserial "
        f"{t['B4']['trips2']['rbc']:.2f}), so H2 is supported: on the pre-registered combined "
        f"violation count the reduction against B4 is from {B4['viol']:.2f} to "
        f"{Pp['viol']:.2f} per day (Holm-adjusted {pv(t['B4']['viol']['p_holm'])}). This "
        f"safety costs {pct(B4['fillA'] - Pp['fillA'])} of priority fill relative to B4 "
        f"({pv(t['B4']['shortA']['p'])}), while secondary fill does not differ significantly "
        f"({pv(t['B4']['shortB']['p'])}).")
    P.figure(FIG / "fig4_policies.png",
             "Machine trips and demand shortfall per policy and regime (means with bootstrap "
             "95 % CIs; 30 days each). 'Severe' and 'correlated' are out-of-sample for the "
             "planners.")
    P.p("The conservative priority rule (B2) is an important reference. It never draws stored "
        "energy for production, so it had no trips and served the most priority demand of all "
        f"non-clairvoyant policies (fill A {B2['fillA']:.3f} versus {Pp['fillA']:.3f}, "
        f"{pv(t['B2']['shortA']['p'])}), but it sheds secondary production whenever current "
        f"supply is short (fill B {B2['fillB']:.3f} versus {Pp['fillB']:.3f}, "
        f"{pv(t['B2']['shortB']['p'])}). The two policies do not differ in trips; the proposed "
        f"planner had safety-load outages on {Pp['days_blackout_pct']:.1f} % of days versus "
        f"{B2['days_blackout_pct']:.1f} % for B2 (two-sided {pv(t['B2']['blackout2']['p'])}), "
        "all during long outages with a failed genset, because its reserve covers the safe "
        "stop plus only one hour of safety load. The clairvoyant reference bounds the value of "
        f"better forecasts: {pct(C['fillA'] - Pp['fillA'])} more priority and "
        f"{pct(C['fillB'] - Pp['fillB'])} more secondary fill. Out of sample, the worst-decile "
        f"priority shortfall of P ({t['H3']['P']:.3f}) was lower than that of B5 "
        f"({t['H3']['B5']:.3f}), but the bootstrap CI of the difference "
        f"[{t['H3']['ci'][0]:.3f}, {t['H3']['ci'][1]:.3f}] includes zero, so H3 is not "
        "supported by its pre-registered criterion, although the paired test over all "
        f"out-of-sample days favours P ({pv(t['H3']['wilcoxon']['p'])}).")
    # ---------------------------------------------------------------- E3/E4
    P.h2("Ablations, Sensitivity and Run Time")
    lab = {"-reserve": "− reserves", "-transition": "− timed transitions",
           "-modes": "− alternative modes", "-coupling": "− utility coupling (B3)",
           "-tree": "− scenario tree (B5)", "Full (proposed)": "Full (proposed)"}
    rows = [["Variant", "Violations/day", "Fill A", "Fill B", "p (vs full)"]]
    for r in N["ablation"]:
        rows.append([lab.get(r["variant"], r["variant"]), f"{r['viol']:.2f}", f"{r['fillA']:.3f}",
                     f"{r['fillB']:.3f}", "–" if r["p_viol"] != r["p_viol"] else
                     ("< 0.001" if r["p_viol"] < 0.001 else f"{r['p_viol']:.3f}")])
    P.table("Ablations (90 days; violations = trips + safety-load outage steps; one-sided "
            "paired Wilcoxon test that the full planner has fewer violations).", rows,
            widths_cm=[4.0, 2.2, 1.6, 1.6, 2.0], bold_rows=(1,))
    ab = {r["variant"]: r for r in N["ablation"]}
    P.p("Removing any ingredient increases violations (Table 3): the reserve "
        f"({ab['Full (proposed)']['viol']:.2f} to {ab['-reserve']['viol']:.2f} per day), timed "
        f"transitions ({ab['-transition']['viol']:.2f}), the scenario tree "
        f"({ab['-tree']['viol']:.2f}) and above all the utility coupling "
        f"({ab['-coupling']['viol']:.2f}); alternative modes matter least "
        f"({ab['-modes']['viol']:.2f}). Without timed transitions the reserve degenerates to "
        "the safety base load, because the planner no longer knows that a stop consumes "
        "energy. " + sens_text(N) + " " + scal_text(N))


def sens_text(N):
    s = N.get("sens")
    if not s:
        return "The sensitivity sweeps were not completed."
    d = {}
    for r in s:
        d[(r["setting"], r["policy"])] = r
    base = [k for k in {r["setting"] for r in s} if k.startswith("baseline")][0]

    def benefit(setting):
        return d[(setting, "B4")]["viol"] - d[(setting, "P")]["viol"]

    need = ["kappa_w=0", "kappa_w=0.6", "dP=1", "dP=3"]
    if any((s_, k_) not in d or d[(s_, k_)]["n"] < 30 for s_ in need for k_ in ("B4", "P")):
        return "[Sensitivity sweeps still running.]"
    kap =[("kappa_w=0", benefit("kappa_w=0")), ("κ = 0.3", benefit(base)),
           ("kappa_w=0.6", benefit("kappa_w=0.6"))]
    dps = [("dP=1", benefit("dP=1")), ("dP=2", benefit(base)), ("dP=3", benefit("dP=3"))]
    mono_k = kap[0][1] <= kap[1][1] <= kap[2][1]
    mono_d = dps[0][1] <= dps[1][1] <= dps[2][1]
    pt = (f"On the 30 severe days, the advantage of P over B4 in violations per day was "
          f"{kap[0][1]:.2f}, {kap[1][1]:.2f} and {kap[2][1]:.2f} for κ = 0, 0.3, 0.6 and "
          f"{dps[0][1]:.2f}, {dps[1][1]:.2f} and {dps[2][1]:.2f} for purge durations of 1, 2 "
          "and 3 steps; ")
    if mono_k and mono_d:
        pt += ("it grows with both coupling and transition duration, consistent with H4, "
               "although the increases are small relative to the confidence intervals.")
    elif mono_d:
        pt += ("it grows with the transition duration but not monotonically with coupling, so "
               "H4 is only partly supported.")
    elif mono_k:
        pt += ("it grows with coupling but not monotonically with the transition duration, so "
               "H4 is only partly supported.")
    else:
        pt += "it is not monotone in either factor, so H4 is not supported."
    small, large = d.get(("E_B_max=84", "P")), d.get(("E_B_max=156", "P"))
    if small and large:
        pt += (f" With a 30 % smaller or larger UPS, P had {small['viol']:.2f} and "
               f"{large['viol']:.2f} violations per day, with fill A {small['fillA']:.3f} and "
               f"{large['fillA']:.3f}.")
    return pt


def scal_text(N):
    sc = N.get("scal")
    if not sc:
        return ""
    by = {(r["machines"], r["H"], r["K"]): r for r in sc}
    m = sorted({r["machines"] for r in sc})
    a = by.get((m[0], 16, 6)); b = by.get((m[-1], 16, 6)); c = by.get((m[-1], 24, 10))
    if not (a and b and c):
        return ""
    return (f"Because identical machines are aggregated, the model size is the same for "
            f"{m[0]} and {m[-1]} machines ({int(a['nvars'])} variables, {int(a['nint'])} "
            f"integer, for H = 16 and K = 6). With a 10-s limit and a tight gap, HiGHS proved "
            f"optimality in {pct(min(r['opt'] for r in sc if r['H'] == 16), 0)}–"
            f"{pct(max(r['opt'] for r in sc if r['H'] == 16), 0)} of these re-plans, whereas the "
            f"larger tree (H = 24, K = 10, {int(c['nint'])} integer variables) almost always "
            "reached the limit; the experiments therefore use the best incumbent after 2 s, "
            "whose optimality is not guaranteed.")


def discussion(P, N):
    r1 = N.get("run1", {})
    P.h1("Discussion and Limitations")
    P.p("The results separate two questions that resilience assessments tend to merge: *which* "
        "degraded configurations can serve the essential functions, and *whether the plant can "
        "always still reach a safe state on the way*. For our plant the first question is "
        "almost answered by single-resource reasoning (Section 5.2); the second is not, and "
        "optimisation that ignores it trades safety for output whenever stored energy looks "
        "idle. The reserve makes this trade explicit and tunable: its safety-load autonomy "
        "$t^s$ is a design parameter that a plant engineer, not the optimiser, should set. With "
        "1 h, the planner matched the rule-based policy in trips but not in safety-load "
        "autonomy during multi-hour outages with a failed genset.")
    P.p("Rule-based shedding remains a strong, transparent baseline; the planner's value lies "
        "in coordinating resources and secondary functions over time. Its lower priority fill "
        "points to the 4-h horizon and a hand-set terminal value, which a value function "
        "learned in simulation could replace: data-driven intelligence can complement the "
        "verifiable optimisation core, e.g. inside an MES or digital twin.")
    msg = ""
    if r1.get("P"):
        msg = (f" In that run the proposed planner had safety violations on "
               f"{pct(r1['P']['any'])} of days, against {pct(N['e2']['P']['any_trip_pct'] / 100)} "
               "after the correction; "
               "both runs are released.")
    P.p("Two methodological lessons emerged. First, the comparison of a first complete run "
        "with the formulation exposed three defects: the chilled-water reserve omitted tank "
        "losses during the purge, warming machines were not covered although a warm-up commits "
        "a machine to becoming hot, and reserve slacks were weighted by branch probability, so "
        "the reserve held only in expectation." + msg + " Second, small sampled scenario trees "
        "can carry spurious information, e.g. an unrelated grid observation that 'predicts' "
        "chiller recovery; reserves that must hold at every node are a safeguard against "
        "acting on such artefacts.")
    P.p("*Limitations.* Plant parameters are illustrative, not measured; results come from "
        "simulation of one layout over 24 h with a time-limited solver, so absolute numbers "
        "should not be generalised. Transition times, protection logic and the hazard model "
        "need validation with plant engineers; operators and quality effects of degraded "
        "modes are not modelled.")


def conclusion(P, N):
    Pp, B4 = N["e2"]["P"], N["e2"]["B4"]
    P.h1("Conclusion")
    P.p("Designing for the day everything fails requires more than knowing which degraded "
        "configurations are feasible: the plant must always be able to reach a safe state with "
        "what it has stored. We expressed this requirement as a linear safe-reachability "
        "reserve inside a non-anticipative scenario-tree MILP for operating-mode planning under "
        "compound utility disruptions. On an open injection-molding benchmark it reduced "
        f"uncontrolled machine trips from {B4['trips']:.2f} to {Pp['trips']:.3f} per day "
        "relative to a final-state planner while serving most priority demand, and it made "
        "the remaining trade-off between output and safety-load autonomy explicit. Future work "
        "will validate parameters with an industrial partner, learn terminal values from "
        "simulation, and extend the method to multi-plant supply networks.")
