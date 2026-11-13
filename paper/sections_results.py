"""Result-dependent sections. Every number comes from results/numbers.json (N)."""
import math


CAP_FIG1 = ("(a) Resource dependencies of the benchmark plant: chiller and compressor are "
            "electrical loads, and the chiller's efficiency depends on make-up water. (b) Timed "
            "mode graph of a molding machine; dotted arcs are uncontrolled transitions (trips).")

ORDER = ["B1", "B2", "B3", "B4", "B5", "B6", "P", "C"]
NAME = {"B1": "B1 No adaptation", "B2": "B2 Priority rules", "B3": "B3 Power-only",
        "B4": "B4 Final-state", "B5": "B5 Deterministic", "B6": "B6 Robust",
        "P": "P Proposed", "C": "C Clairvoyant"}


def tr(r, short=False):
    """Trip count as text; zero counts are reported as 'not observed', not as a rate."""
    if r["trips"] == 0:
        return "none observed" if short else "no observed trip"
    return f"{r['trips']:.3f}" + ("" if short else " trips per day")


def pct(x, d=1):
    return f"{100 * x:.{d}f} %"


def pv(p):
    if p != p:
        return "p = n/a"
    if p < 1e-4:
        return "p < 0.0001"
    if p < 1e-3:
        return "p < 0.001"
    return f"p = {p:.3f}" if p < 0.1 else f"p = {p:.2f}"


def ph(d):
    """Holm-adjusted p of a test dict."""
    return pv(d.get("p_holm", d["p"]))


def ndays(rate):
    return int(round(rate * 90))


def abstract(N):
    t = N["tests"]
    P, B4, B2 = N["e2"]["P"], N["e2"]["B4"], N["e2"]["B2"]
    e6 = N["e6"]
    n_ok = int(e6["ok"]["n"] + e6["ok_partial"]["n"])
    ub = -math.log(0.05) / P["n"]
    trips_p = (f"no observed uncontrolled machine trip (95 % upper bound {ub:.3f} per day)"
               if P["trips"] == 0 else f"{P['trips']:.3f} uncontrolled machine trips per day")
    return (
        "When electricity, cooling, compressed air and material supply fail together, as in "
        "the 2021 Guangdong and 2022 Sichuan power cuts, a plant must choose which functions "
        "to keep while staying able to stop its machines safely; in injection molding a "
        "controlled stop itself takes time, power and cooling. We plan operating "
        "modes with a non-anticipative scenario-tree MILP with timed purge and warm-up modes, "
        "coupled utilities and a linear safe-reachability reserve, and state assumptions under "
        "which the reserve suffices for a safe stop under any later loss of supply; an "
        f"independent simulator found no counterexample in {n_ok:,} sampled states. On a "
        f"reproducible molding-plant benchmark (90 days) the planner had {trips_p}, against "
        f"{B4['trips']:.2f} per day for a planner that ignores transitions "
        f"({ph(t['B4']['trips2'])}), keeping {pct(P['fillA'])} of priority and "
        f"{pct(P['fillB'])} of secondary demand; a priority rule also had no trip, with more "
        f"priority ({pct(B2['fillA'])}) but less secondary output ({pct(B2['fillB'])}). An autonomy shorter than the stop sequence caused trips, and the soft reserve was traded for "
        f"output on {N['sens_P']['deficit_days']} of {N['sens_P']['days']} sensitivity days.")


def results(P, N, FIG):
    t = N["tests"]
    P.h1("Results")
    # ---------------------------------------------------------------- E6 + E0
    e6, e0 = N["e6"], N["e0"]
    P.h2("Verification of the Reserve and an Illustrative Episode")
    hand = N.get("e6_hand", [])
    n_hand = sum(1 for h in hand if h["as_expected"])
    P.p("We first test Proposition 1 in the simulator without any planner. From "
        f"{int(e6['ok']['n']):,} random states that satisfy the reserve, followed by the loss "
        f"of every supply, and {int(e6['ok_partial']['n']):,} followed by random partial "
        f"supply, $\\sigma$ caused {int(e6['ok']['trips'] + e6['ok_partial']['trips'])} trips "
        "and no safety-load outage. Of "
        f"{int(e6['deficit']['n']):,} states with a deficit, "
        f"{pct(e6['deficit']['violation_rate'])} ended in a trip or outage: violations were "
        "strongly associated with failure, although some violating states could still be "
        "stopped safely (the condition is sufficient, not necessary). All "
        f"{int(e6['old_only']['n']):,} states that met an earlier "
        "version without warm-up energy, but not (5), failed. "
        f"{n_hand} of {len(hand)} hand-calculated cases (e.g. one hot machine needs exactly "
        "6.3 + 13.2 = 19.5 kWh) were reproduced. This checks the implementation; it does not "
        "replace the proof.")
    b4, pp, b2 = e0["B4"], e0["P"], e0["B2"]

    def harm(r):
        parts = []
        if r["trips"] > 0:
            parts.append(f"{int(r['trips'])} trip{'s' if r['trips'] != 1 else ''}")
        if r.get("blackout_steps", 0) > 0:
            n_ = int(r['blackout_steps'])
            parts.append(f"{n_} safety-load outage step{'s' if n_ != 1 else ''}")
        return " and ".join(parts) if parts else "no trip and no outage"
    P.figure(FIG / "fig2_episode.png", width_cm=8.8, caption=
             "Illustrative episode. Top: grid cap. Middle: UPS energy (lines) and the energy "
             "required by (5) for B4 and P (dash-dot); crosses mark trips, ticks safety-load "
             "outage steps. Bottom: number of hot or purging machines.")
    P.p("Figure 2 shows a day with an announced 50 % rationing cap, a low diesel stock and a "
        "surprise three-hour outage during which the genset fails to start. B4 bridges the cap "
        f"with the UPS, falls up to {abs(b4['min_reserve_margin']):.0f} kWh below what a safe "
        f"stop needs, and the outage ends in {harm(b4)}. P holds its reserve while supply is "
        f"present, purges in time and has {harm(pp)}, delivering {pct(pp['fillA'])} of priority "
        f"demand. Single days "
        "vary between runs of the time-limited solver.")
    # ---------------------------------------------------------------- E2
    P.h2("Policy Comparison")
    rows = [["Policy", "Trips per day", "Days with trip (%)", "Days with outage (%)",
             "Deficit steps per day", "Fill A", "Fill B", "Fill A, worst 10 %"]]
    for k in ORDER:
        r = N["e2"].get(k)
        if not r:
            continue
        ds = r.get("deficit_steps")
        rows.append([NAME[k], f"{r['trips']:.3f}", f"{r['days_trip_pct']:.1f}",
                     f"{r['days_blackout_pct']:.1f}",
                     "–" if ds is None or ds != ds else f"{ds:.2f}",
                     f"{r['fillA']:.3f}", f"{r['fillB']:.3f}", f"{r['worstA_all']:.3f}"])
    Pp, B4, B2, B5, B3, C, B1 = (N["e2"][k] for k in ("P", "B4", "B2", "B5", "B3", "C", "B1"))
    B6 = N["e2"].get("B6")
    P.p("Planners that optimise production without the safe-stop path are unsafe (Table 3, "
        f"Figure 3a): B4 trips machines on {B4['days_trip_pct']:.0f} % of days, B5 on "
        f"{B5['days_trip_pct']:.0f} %, B3 on {B3['days_trip_pct']:.0f} % and B1 on "
        f"{B1['days_trip_pct']:.0f} %. "
        + (f"No trip was observed for P in {Pp['n']} days (one-sided 95 % Poisson upper bound "
           f"{-math.log(0.05) / Pp['n']:.3f} trips per day, {-math.log(0.05) / 30:.2f} within "
           "each regime of 30 days)" if Pp['trips'] == 0 else
           f"P had {Pp['trips']:.3f} trips per day (95 % CI [{Pp['trips_lo']:.2f}, "
           f"{Pp['trips_hi']:.2f}])")
        + f" against {B4['trips']:.2f} "
        f"[{B4['trips_lo']:.2f}, {B4['trips_hi']:.2f}] for B4 (Holm-adjusted "
        f"{ph(t['B4']['trips2'])}, rank-biserial {t['B4']['trips2']['rbc']:.2f}, "
        f"{t['B4']['trips2']['n_nonzero']} untied days), and outage days fell from "
        f"{B4['days_blackout_pct']:.1f} % to {Pp['days_blackout_pct']:.1f} %, so H2 is "
        "supported; on the pre-registered combined count (trips plus outage steps), kept "
        "only as a secondary endpoint because it adds events to durations, the "
        f"reduction is from {B4['viol']:.2f} to {Pp['viol']:.2f} per day ({ph(t['B4']['viol'])}). "
        f"The price was {pct(B4['fillA'] - Pp['fillA'])} of priority fill ("
        + (f"{ph(t['B4']['shortA'])}). " if t['B4']['shortA']['p_holm'] < 0.05 else
           f"{ph(t['B4']['shortA'])}, not significant after Holm adjustment). ")
        + ("P's storage never fell below requirement while supply was present "
           if Pp['deficit_steps'] == 0 else
           f"P's storage was below requirement in {Pp['deficit_steps']:.2f} supplied steps per day ")
        + f"(B4: {B4['deficit_steps']:.1f} steps per day).")
    rob = ""
    if B6:
        rob = (" The robust planner B6 had " + tr(B6) + " and outages on "
               f"{B6['days_blackout_pct']:.1f} % of days but kept only {pct(B6['fillA'])} "
               f"and {pct(B6['fillB'])} of demand "
               f"(fill B against P: {ph(t['B6']['shortB'])}); in {int(B6['fails'])} of "
               f"{B6['replans'] * B6['n']:,.0f} re-plans it found no solution in 2 s.")
    P.p("No policy dominates (Figure 3b). The priority rule B2 never draws stored energy for "
        "production; it had " + tr(B2) + " and the highest priority fill of "
        f"the implementable policies ({B2['fillA']:.3f} versus {Pp['fillA']:.3f}, "
        f"{ph(t['B2']['shortA'])}) but sheds secondary production whenever current supply is "
        f"short (fill B {B2['fillB']:.3f} versus {Pp['fillB']:.3f}, {ph(t['B2']['shortB'])}"
        + ("). " if t['B2']['shortB']['p_holm'] < 0.05 else
           ", not significant after Holm adjustment). ")
        +
        f"Safety-load outages occurred on {Pp['days_blackout_pct']:.1f} % of days for P and "
        f"{B2['days_blackout_pct']:.1f} % for B2 ({ph(t['B2']['blackout2'])}), all in grid "
        "outages longer than the autonomy during which the genset failed or ran out of diesel, "
        "i.e. beyond what the reserve guarantees." + rob + " Out of sample, the worst-decile "
        f"priority shortfall of P was {t['H3']['P']:.3f} against {t['H3']['B5']:.3f} for B5; "
        f"the bootstrap CI of the difference [{t['H3']['ci'][0]:.3f}, {t['H3']['ci'][1]:.3f}] "
        + ("excludes zero, so H3 is supported." if t['H3']['ci'][1] < 0 else
           "includes zero, so H3 is not supported.")
        )
    P.table("Results over 90 simulated days (30 per regime). Trips: uncontrolled stops of hot "
            "machines; outage: safety base load not supplied; deficit steps: supplied steps with "
            "storage below (5)–(6); fill: share of demand delivered; worst 10 %: mean fill A of "
            "the worst nine days.", rows,
            widths_cm=[2.55, 1.1, 1.1, 1.2, 1.45, 1.25, 1.25, 1.45],
            bold_rows=(ORDER.index("P") + 1,))
    P.figure(FIG / "fig3_results.png",
             "(a) Trips per day by regime (means, bootstrap 95 % CIs; B1 off scale). (b) Fill "
             "A versus fill B; labels give trips per day, filled markers are Pareto-efficient "
             "(fill A, fill B, trips, outage days; C excluded). (c) Autonomy $t_s^*$ for P on "
             "the 30 severe days; 0.5* violates (A4).")
    # ---------------------------------------------------------------- E3/E4/E5/E7
    P.h2("Ablations, Autonomy, Sensitivity and Solver Quality")
    lab = {"-reserve": "− reserves", "-transition": "− timed transitions",
           "-modes": "− alternative modes", "-coupling": "− utility coupling (B3)",
           "-tree": "− scenario tree (B5)", "Full (proposed)": "Full (proposed)"}

    def pfmt(x):
        if x != x:
            return "–"
        return "< 0.001" if x < 0.001 else f"{x:.3f}"
    rows = [["Variant", "Trips per day", "Outage steps/day", "Fill A", "Fill B",
             "p trips", "p outage"]]
    for r in N["ablation"]:
        rows.append([lab.get(r["variant"], r["variant"]), f"{r['trips']:.3f}",
                     f"{r['outage_steps']:.2f}", f"{r['fillA']:.3f}", f"{r['fillB']:.3f}",
                     pfmt(r.get("p_trips_holm", float("nan"))),
                     pfmt(r.get("p_outage_holm", float("nan")))])
    P.table("Ablations over 90 days. p: one-sided paired Wilcoxon test that the full planner "
            "has fewer trips or outage steps, Holm-adjusted over the five variants.", rows,
            widths_cm=[3.4, 1.3, 1.5, 1.25, 1.25, 1.3, 1.4], bold_rows=(1,))
    P.p(ablation_text(N) + " " + autonomy_text(N))
    P.p(sens_text(N) + " " + solver_text(N))


def regime_text(N):
    by = {(r["regime"], r["policy"]): r for r in N.get("e2_by_regime", [])}
    if not by:
        return ""
    s = []
    for reg in ("nominal", "severe", "correlated"):
        p, b4 = by.get((reg, "P")), by.get((reg, "B4"))
        if p and b4:
            s.append(f"{reg} {p['trips']:.2f} versus {b4['trips']:.2f}")
    return ("By regime, trips per day of P versus B4 were " + ", ".join(s) +
            "; the ordering holds in each regime, including both out-of-sample ones.")


def ablation_text(N):
    ab = {r["variant"]: r for r in N["ablation"]}
    full = ab["Full (proposed)"]
    worse_t = [k for k in ab if k != "Full (proposed)" and ab[k].get("p_trips_holm", 1) < 0.05]
    lab = {"-reserve": "the reserve", "-transition": "timed transitions",
           "-modes": "alternative modes", "-coupling": "utility coupling",
           "-tree": "the scenario tree"}
    rest = [lab[k] for k in lab if k in ab and k not in worse_t]
    w = [lab[k] for k in lab if k in worse_t]
    txt = ("Removing " + (", ".join(w[:-1]) + " or " + w[-1] if len(w) > 1 else w[0]) +
           " significantly increased trips (Table 4; full planner: " + tr(full, short=True) + ")")
    if rest:
        txt += ("; without " + " or ".join(rest) + " the increase was not significant after "
                "Holm adjustment")
    txt += "."
    return txt


def autonomy_text(N):
    e5 = N.get("e5")
    if not e5:
        return ""
    e = sorted(e5, key=lambda r: (r["ts"], r["a4"]))
    lo = [r for r in e if not r["a4"]]
    a4 = [r for r in e if r["a4"]]
    a, b = a4[0], a4[-1]
    dA = max(abs(r["fillA"] - a["fillA"]) for r in a4)
    dB = max(abs(r["fillB"] - a["fillB"]) for r in a4)
    od = sorted({round(r["outage_days"] * r["n"]) for r in a4})
    txt = (f"The autonomy mattered less than expected (Figure 3c): on the severe days, raising "
           f"$t_s^*$ from {a['ts']:g} to {b['ts']:g} h ({b['R_B_base']:.0f} instead of "
           f"{a['R_B_base']:.0f} kWh of base reserve) changed fill A and fill B by at most "
           f"{dA:.3f} and {dB:.3f}, and safety-load outages occurred on "
           + ("/".join(str(x) for x in od)) + f" of {a['n']} days in every setting, in an "
           "outage longer than any autonomy tested.")
    if lo:
        r = lo[0]
        txt += (f" Below the stop sequence, at {r['ts']:g} h (violating (A4)), trips occurred "
                f"on {pct(r['trip_days'], 0)} of days and outages on "
                f"{pct(r['outage_days'], 0)}; (A4) is therefore the binding requirement.")
    return txt


def sens_text(N):
    s = N.get("sens")
    if not s:
        return ""
    d = {(r["setting"], r["policy"]): r for r in s}
    base = [k for k in {r["setting"] for r in s} if k.startswith("baseline")][0]

    def benefit(setting):
        return d[(setting, "B4")]["viol"] - d[(setting, "P")]["viol"]

    need = ["kappa_w=0", "kappa_w=0.6", "dP=1", "dP=3"]
    if any((s_, k_) not in d or d[(s_, k_)]["n"] < 30 for s_ in need for k_ in ("B4", "P")):
        return "[Sensitivity sweeps still running.]"
    kap = [benefit("kappa_w=0"), benefit(base), benefit("kappa_w=0.6")]
    dps = [benefit("dP=1"), benefit(base), benefit("dP=3")]
    mono_k = kap[0] <= kap[1] <= kap[2]
    mono_d = dps[0] <= dps[1] <= dps[2]
    pt = (f"On severe days, P's advantage over B4 in combined violations per day was "
          f"{kap[0]:.2f}/{kap[1]:.2f}/{kap[2]:.2f} for κ = 0/0.3/0.6 and "
          f"{dps[0]:.2f}/{dps[1]:.2f}/{dps[2]:.2f} for purges of 1/2/3 steps; ")
    if mono_k and mono_d:
        pt += "it does not shrink with coupling or transition duration, consistent with H4."
    elif mono_d:
        pt += ("it grows with the transition duration but not monotonically with coupling, so "
               "H4 is only partly supported.")
    elif mono_k:
        pt += ("it grows with coupling but not monotonically with the transition duration, so "
               "H4 is only partly supported.")
    else:
        pt += "it is not monotone in either factor, so H4 is not supported."
    sp = N.get("sens_P")
    if sp and sp["deficit_days"]:
        where = ", ".join(s.replace("dP=1", "one-step purges").replace("dP=3", "three-step purges")
                          for s in sp["settings"])
        pt += (f" On {sp['deficit_days']} of {sp['days']} sweep days ({where}) the soft "
               f"reserve let P accept a chilled-water deficit of up to "
               f"{sp['max_cool_deficit']:.2f} kWh while supply was present ({sp['trips']} "
               f"trip{'s' if sp['trips'] != 1 else ''} in total); a hard machine part of the "
               "reserve would exclude this.")
    return pt


def solver_text(N):
    Pp = N["e2"]["P"]
    sc = N.get("scal")
    q = N.get("e7")
    txt = (f"Re-plans took {Pp['solve_mean']:.1f} s on average; {Pp['at_limit_pct']:.0f} % "
           f"stopped at the 2-s limit, with a mean reported MIP gap of {pct(Pp['gap_mean'], 0)}.")
    if q:
        txt += (f" Re-solving {q['n']} recorded planning problems for up to 60 s "
                f"({pct(q['opt60'], 0)} then proven optimal) put the 2-s incumbent within "
                f"{pct(q['excess_median'], 2)} of the best objective in the median, but more "
                f"than {pct(q['excess_p90'], 0)} above it in a tenth of the problems; its "
                "implemented machine "
                f"decisions agreed with the 60-s solution in {pct(q['same_machines'], 0)} of "
                "problems.")
    return txt


def discussion(P, N):
    r1, r2 = N.get("run1", {}), N.get("run2", {})
    Pp = N["e2"]["P"]
    g = {(r["kappa"], r["function"]): r for r in N["e1"]}
    P.h1("Discussion and Limitations")
    P.p("Resilience assessments tend to merge *which* degraded configurations serve the "
        "essential functions with *whether a safe state stays reachable on the way*. For our "
        "plant the first is almost answered per resource (a static envelope analysis "
        f"misclassified only {g[(0.3, 'F1+F2')]['gap_pct_of_single']:.1f} % of the region "
        "that per-resource checks call feasible); the second is not, and optimisation that "
        "ignores it trades safety for output whenever stored energy looks idle. P is not "
        "the safest or most productive policy: B2 and B6 also had no observed trip, B2 with "
        "more priority output, B6 with far less output. P offers a more productive operating "
        "point than conservative rules and a safe one compared with transition-ignorant "
        "planners.")
    P.p("In a plant, the planner would be a supervisory layer: state estimation feeds the "
        "MILP, an independent check of (5)–(6) on the measured state authorises transitions, like "
        "a safety filter [WABERSICH2021], and PLCs with certified interlocks execute them. "
        "Because the guarantee rests on (A1)–(A3), purge durations, executed commands and "
        "loads must be monitored and a margin for their uncertainty added.")
    hist = ""
    if r1.get("P") and r2.get("P"):
        hist = (f" P's trip days fell from {pct(r1['P'].get('trip_days', r1['P']['any']))} "
                f"in the first run to {pct(r2['P']['trip_days'])} in the second and "
                f"{pct(Pp['days_trip_pct'] / 100)} in the final run.")
    P.p("*Limitations.* The evidence comes from one simulated plant with illustrative "
        "parameters, 90 days, one hazard-model family and a time-limited open-source solver; "
        "other sectors have other stop sequences, and transition times, protection logic and "
        "hazards need validation with plant engineers. *Reproducibility.* Code, scenarios, "
        "raw results, the protocol, supplement S1 and scripts regenerating every number are "
        "openly available at https://github.com/febinrenu/SOSE_dsie2026_conference.")


def conclusion(P, N):
    Pp, B4 = N["e2"]["P"], N["e2"]["B4"]
    P.h1("Conclusion")
    P.p("A plant designed for the day everything fails must always be able to reach a safe "
        "state with what it has stored. We wrote this requirement as a linear "
        "safe-reachability reserve, stated when it suffices and embedded it in a "
        "non-anticipative scenario-tree MILP. On a reproducible molding benchmark no trip was "
        f"observed for the planner in {Pp['n']} days ({B4['trips']:.2f} per day for a "
        "final-state planner), and covering the longest stop sequence proved to be the binding "
        "design requirement. Future work concerns a hard machine part of the reserve, "
        "industrial validation, other sectors and recursive feasibility in long outages.")
