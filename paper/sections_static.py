"""Result-independent sections of the paper (introduction, related work,
formulation, set-up). Numbers that come from experiments are injected by
build_paper.py from results/numbers.json."""

TITLE = ("Beyond Failure Prevention: Reserve-Constrained Operating-Mode Planning for "
         "Smart Manufacturing under Compound Utility Disruptions")
AUTHORS = [("Febin K RENU", "", True), ("Johann Shoni GEORGE", "", False),
           ("Rishi Jayanath A", "", False), ("Adwaith SAJIKUMAR", "", False),
           ("G. Naveen SUNDAR", "", False), ("D. NARMADHA", "", False)]
AFFILS = [("", "Department of Computer Science and Engineering, Karunya Institute of "
               "Technology and Sciences, Coimbatore, India")]
CORRESPONDING = ("Corresponding author: Febin K Renu, Department of Computer Science and "
                 "Engineering, Karunya Institute of Technology and Sciences, Karunya Nagar, "
                 "Coimbatore 641114, Tamil Nadu, India; E-mail: febink@karunya.edu.in.")
KEYWORDS = ("intelligent manufacturing, graceful degradation, operational resilience, "
            "safe reachability, stochastic programming, injection molding, power rationing")


def intro(P):
    P.h1("Introduction")
    P.p("Smart factories are usually designed for the day everything works. In late September "
        "2021, coal shortages and energy-intensity controls led Guangdong authorities and grid "
        "companies to ration industrial electricity: factories in Shenzhen, Dongguan and Shantou "
        "were told to halt production for several days per week, and some fell back on diesel "
        "generators [CAIXIN2021]. In August "
        "2022, a heatwave and drought cut hydropower in Sichuan, and industrial users in 19 "
        "prefecture-level areas were ordered to suspend production [CHINADAILY2022]. "
        "Such events are compound: electricity, cooling water, compressed air, connectivity and "
        "material supply degrade together, and the plant's own utilities couple them, because "
        "chillers and air compressors are themselves electrical loads.")
    P.p("In injection molding, an uncontrolled loss of power or cooling leaves degraded "
        "polymer in the barrel (hours of clean-out), whereas a controlled stop (purge) takes "
        "tens of minutes and itself consumes electricity and cooling. Take one hot machine on "
        "a rationed grid with 15 kWh in the UPS: holding it is feasible in every steady-state "
        "sense, but if the grid fails and the genset does not start, the purge needs 6.3 kWh "
        "and the 10-kW safety load 13.2 kWh until the stop is complete. The *path* to a safe "
        "state, not only the current configuration, must stay affordable with what is stored.")
    P.p("Resilience research has reviewed such capabilities [LENG2025], characterised "
        "tolerable degradations [MATEI2025] and argued for designing around essential "
        "functions [NAPOLEONE2026]; ISO/IEC 9837:2026 defines resilience as the ability to "
        "provide required capability when facing adversity [ISO9837]. Static feasibility "
        "checks assess a configuration, not what it costs to leave it. Missing is an "
        "operational method that chooses degraded modes under uncertain, simultaneous utility "
        "disruptions while keeping a safe stop reachable. We contribute (i) a linear "
        "**safe-reachability reserve** for timed modes and coupled utilities, with assumptions "
        "under which it is *sufficient* for a safe stop under any later loss of supply; "
        "(ii) a **non-anticipative scenario-tree MILP** that embeds it in rolling-horizon "
        "operating-mode planning; and (iii) a reproducible benchmark with an independent "
        "simulator, seven baselines (one robust), ablations and out-of-sample regimes under a "
        "pre-registered protocol.")


def related(P):
    P.h1("Related Work")
    P.p("Matei and Zhenirovskyy "
        "characterise offline which machine-capacity degradations keep production "
        "requirements satisfiable and leave online reconfiguration open [MATEI2025]; Napoleone "
        "et al. map essential functions of brownfield systems at the design level "
        "[NAPOLEONE2026]. Energy-flexible production planning adapts schedules to supply, often "
        "with on/stand-by/off machine states [GAHM2016,BANK2019]; reactive and stochastic "
        "scheduling handles disruptions [VIEIRA2003,LI2008]; microgrid restoration and energy "
        "hubs couple carriers and storage but treat loads as instantly sheddable "
        "[CHEN2016,GEIDL2007]. Invariant sets [BLANCHINI1999], viability "
        "[AUBIN2009], barrier functions [AMES2017] and safety filters that keep a backup "
        "trajectory to a safe set [WABERSICH2021] formalise staying able to reach safety for "
        "continuous dynamics. Multistage stochastic programming with non-anticipativity and CVaR "
        "supplies the planning machinery [BIRGE2011,ROCKAFELLAR2000]. Our reserve is closest "
        "to a safety filter's backup plan (Table 1), which is optimised online for continuous "
        "dynamics; the reserve bounds in closed form the storage needed for the worst-case "
        "stop of a discrete timed mode graph, linearly in mode counts, so it adds two "
        "constraints per node of a scenario-tree MILP.")
    P.table("Positioning (judged from the cited works): manufacturing (M), coupled utilities "
            "with storage (U), non-anticipative uncertainty (N), timed transitions (T), "
            "guaranteed safe-stop path (S); + yes, (+) partly, – no.", [
                ["Strand", "M", "U", "N", "T", "S"],
                ["Resilience capacity [MATEI2025]", "+", "–", "–", "(+)", "–"],
                ["Essential functions [NAPOLEONE2026]", "+", "–", "–", "–", "–"],
                ["Energy-flexible scheduling [GAHM2016,BANK2019]", "+", "(+)", "(+)", "(+)",
                 "–"],
                ["Scheduling under uncertainty [VIEIRA2003,LI2008]", "+", "–", "+", "(+)", "–"],
                ["Microgrids, energy hubs [CHEN2016,GEIDL2007]", "–", "+", "+", "–", "–"],
                ["Safety filters, invariance [BLANCHINI1999,WABERSICH2021]", "–", "–", "(+)",
                 "–", "+"],
                ["This paper", "+", "+", "+", "+", "+"],
            ], widths_cm=[6.4, 0.9, 0.9, 0.9, 0.9, 0.9], bold_rows=(7,))


def formulation(P, fig1=None, cap1=""):
    P.h1("Problem Formulation")
    P.h2("Plant, Timed Modes and Scope of Safety")
    P.p("A plant consists of families $f$ of $N_f$ identical machines, downstream cells "
        "(assembly, vision inspection), utilities (rationable grid connection, genset with "
        "diesel stock, UPS battery, chiller with chilled-water tank, compressor with air "
        "receiver) and material stock (Figure 1). Functions are prioritised: F0 safety, F1 the "
        "priority order (family A), F2 secondary output (family B), F4 non-essential loads. "
        "Each machine follows a timed mode graph: PROD at rate $\\lambda$ and HOLD (hot, no "
        "output); a controlled stop passes through PURGE for $d_P$ steps to the safe state "
        "OFF; a restart passes through HEAT for $d_H$ steps and cannot be interrupted once "
        "commanded. We separate *transition safety* (every hot, purging or warming machine "
        "can complete a controlled stop; an uncontrolled loss of power or cooling is a TRIP), "
        "*safety-service continuity* (the base load $P^0$ for controls, ventilation and "
        "emergency lighting is supplied) and *plant safety* in general, which remains with "
        "certified protection (interlocks, PLC safety functions) that the planner does not "
        "replace. The reserve guarantees the first two, the second for a stated autonomy "
        "(Proposition 1); trips and safety-load outages are measured separately.")
    if fig1:
        P.figure(fig1, cap1, width_cm=8.6)
    P.h2("Scenario Tree and Constraints")
    P.p("Announced disruptions (rationing caps, water restrictions, heatwaves) are known; "
        "surprise disruptions (outages, genset failure to start, chiller, compressor and network "
        "faults, late deliveries) are sampled from a hazard model into $K=6$ continuations "
        "(probability $0.95/K$ each) plus a stress branch (all supply lost for 3 h, probability 0.05); the "
        "tree is rebuilt at every re-plan. Scenarios with identical observable history up to step "
        "$k$ share one decision node $n$ with probability $\\pi_n$, parent $p(n)$ and "
        "$j$-step ancestor $a(n,j)$, so decisions are implementable without hindsight. For each "
        "family, integer purge starts $s^P_{f,n}$ and warm-up starts $s^H_{f,n}$ drive the "
        "numbers of hot ($H$), purging ($U$), warming ($W$) and off ($O$) machines:")
    P.eq(r"H_{f,n}=H_{f,p(n)}+s^{H}_{f,a(n,d_H)}-s^{P}_{f,n},\;\;"
         r"U_{f,n}=U_{f,p(n)}+s^{P}_{f,n}-s^{P}_{f,a(n,d_P)},")
    P.p("analogously for $W$ and $O$, with $H+U+W+O=N_f-R_{f,k}$ ($R$: machines in clean-out "
        "after a trip) and production $0\\le\\lambda_{f,n}\\le H_{f,n}$ in machine "
        "equivalents within the 15-min step $\\Delta$. Grid $g_n$, genset $G_n$ and battery "
        "discharge/charge $b^-_n, b^+_n$ balance the load, including chiller and compressor:")
    P.eq(r"g_n+G_n+b^{-}_n-b^{+}_n=P^{0}+\sum_{f}p^{\top}m_{f,n}"
         r"+Q_n/\mathrm{COP}(w_n)+\sigma A_n+L_n,")
    P.p(r"where $m_{f,n}=(H_{f,n},\lambda_{f,n},U_{f,n},W_{f,n})$ has unit powers "
        "$p=(P^i,P^v,P^u,P^h)$, $Q_n$ is chiller output, $A_n$ compressed air, $L_n$ other "
        "loads, $g_n$ is bounded by the (rationed) cap and "
        "$\\mathrm{COP}(w)=\\mathrm{COP}_0(1-\\kappa(1-w))$ falls with restricted make-up "
        "water $w$, which is exogenous at each node, so (2) is linear. Storages follow linear "
        "balances, e.g. $e^B_n=e^B_{p(n)}+\\Delta(\\eta b^+_n-b^-_n/\\eta)$ and "
        "$e^C_n=e^C_{p(n)}+\\Delta(Q_n-\\sum_f q^{\\top}m_{f,n}-Q^\\ell)$ with unit cooling loads $q$; "
        "air, diesel and resin are analogous, and inspection, assembly and material limits "
        "bound the output (all equations and parameters: supplementary material S1).")
    P.h2("Safe-Reachability Reserve")
    P.p("Let $r^P_{f,n}$ and $r^H_{f,n}$ be the purge and warm-up steps that the machines of "
        "family $f$ still need after step $n$ to reach OFF, and $t_s^*=\\mathrm{max}(t_s,(d_H+d_P)"
        "\\Delta)$ the safety-load autonomy:")
    P.eq(r"r^{P}_{f,n}=d_P(H_{f,n}+W_{f,n})+\sum_{j=0}^{d_P-2}(d_P-1-j)\,s^{P}_{f,a(n,j)},")
    P.eq(r"r^{H}_{f,n}=\sum_{j=0}^{d_H-2}(d_H-1-j)\,s^{H}_{f,a(n,j)}.")
    P.p("The reserve requires, at every node,")
    P.eq(r"e^{B}_{n}+\xi^{B}_{n}\ge\frac{\Delta}{\eta}\sum_{f}\left(P^{u}r^{P}_{f,n}"
         r"+P^{h}r^{H}_{f,n}\right)+\frac{P^{0}t_s^{*}}{\eta},")
    P.eq(r"e^{C}_{n}+\xi^{C}_{n}\ge\Delta\sum_{f}\left((Q^{u}+Q^{\ell})\,r^{P}_{f,n}"
         r"+Q^{\ell}\,r^{H}_{f,n}\right),")
    P.p("with battery efficiency $\\eta$, purge cooling $Q^u$ and tank standing loss "
        "$Q^\\ell$ and slacks $\\xi\\ge 0$. The tank loses $Q^\\ell\\Delta$ per step; charging it "
        "per remaining machine-step over-counts it, because a stop lasts no longer than its "
        "longest machine sequence. We assume: (A1) the UPS power rating covers "
        "$P^0+\\sum_f N_f\\,\\mathrm{max}(P^u,P^h)$ and the tank, pumps and distribution can "
        "deliver $\\sum_f N_f Q^u$ (24 kW here) at supply temperature, with pump power included "
        "in $P^u$ and $P^0$, $e^C$ counting only usable chilled water and $\\eta$ constant; "
        "(A2) a purge needs only electricity and chilled water from the tank, a warm-up only "
        "electricity; (A3) commands are executed with the modelled durations and loads; (A4) "
        "$t_s^*\\ge(d_H+d_P)\\Delta$, which the definition of $t_s^*$ enforces.")
    P.p("**Proposition 1** (sufficiency). *If (5) and (6) hold with* $\\xi=0$ *at the end of a step, "
        "then the law* $\\sigma$ *(stop every hot machine, let every warm-up finish and then "
        "stop it, shed all other loads, stop charging, chiller and compressor) brings every "
        "machine to OFF within* $d_H+d_P$ *steps without a trip and supplies* $P^0$ *for* "
        "$t_s^*$*, for every subsequent availability of grid, genset, chiller, water, "
        "compressor and network.*")
    P.p("*Proof sketch.* External supply only reduces the draw on storage, so the "
        "simultaneous loss of all supply is the worst case. Under $\\sigma$ a machine with "
        "remaining warm-up steps draws $P^h$ for them and then $P^u$ for $d_P$ steps, a hot "
        "machine $P^u$ for $d_P$ steps and a purging machine $P^u$ for its remaining steps; "
        "adding $P^0$ over $t_s^*$, which outlasts every sequence (A4), the energy delivered "
        "equals $\\eta$ times the right side of (5), so the battery cannot "
        "empty before the last machine is OFF and $P^0$ has been served for $t_s^*$, and by "
        "(A1) neither the UPS rating nor the cooling delivery rate binds. The cooling drawn "
        "in each step is at most "
        "$\\sum Q^u$ over purging machines plus $Q^\\ell$, whose sum over the remaining steps "
        "is bounded by (6). Hence neither the power nor the cooling balance "
        "can force a trip. $\\square$")
    P.p("The condition is sufficient, not necessary, covers neither execution faults (A3) "
        "nor the time after $t_s^*$, and is not recursively feasible in a long outage, where "
        "the base-load term is consumed. Reserve and balances therefore carry slacks, "
        "penalised at every node rather than in expectation, so that a low-probability branch "
        "cannot hide a deficit; the total penalty then depends on the tree's branching, which "
        "penalising the largest normalised violation would avoid.")
    P.h2("Objective and Solution")
    P.p("With $z_n=(B^A_n,B^B_n,h_n,s_n,u_n)$ collecting the backlogs of both families, shed "
        r"non-essential load, switching count and energy and fuel use, weighted by $\omega$, "
        "the planner minimises")
    P.eq(r"\sum_{n}\Big(\pi_n\,\omega^{\top}z_n+M_R(\xi^{B}_n+\xi^{C}_n)\Big)+V_{\mathrm{term}}"
         r"+\beta\,\mathrm{CVaR}_{\alpha}\Big(\sum_{k}w_A B^{A}_{n(s,k)}\Big),")
    P.p("where $V_{\\mathrm{term}}$ values terminal storage and safety stock and the CVaR "
        "of the priority backlog ($\\alpha=0.8$, $\\beta=0.5$) is linearised as in "
        "[ROCKAFELLAR2000]. Priorities use separated weights, not a lexicographic solve; the "
        "production benefit over the tree is at most $w_A N U H^2\\approx10^5$, the penalty "
        "$M_R$ for one kWh of deficit, while one more hot machine adds 6.3 kWh to the "
        "requirement. The reserve is nevertheless soft: a deficit much smaller than one "
        "machine's requirement can be cheaper than lost output, so the planner may accept "
        "it (Section 5.3). The model is "
        "re-solved in a rolling horizon ($H=16$ steps, hourly and at every observed change) "
        "with HiGHS [HUANGFU2018] under a 2-s limit, using the best incumbent; if none is "
        "found, the priority rule B2 acts for that step. Identical machines are aggregated "
        "into integer counts; all weights are listed in Table 2.")


def setup(P, N):
    P.h1("Experimental Set-up")
    P.p("*Benchmark.* Four 250-t-class molding machines in two families, an assembly cell, "
        "vision inspection with a manual fallback when the MES is down, a chiller with tank, "
        "a compressor with receiver, a 120 kWh/100 kW UPS, a 150 kW genset and a 300 kW grid "
        "contract (Table 2). Values are illustrative engineering values of realistic magnitude "
        "[THIRIEZ2006,DOE2016], not measurements; a trip costs a 2-h clean-out, and (A4) "
        "raises the nominal autonomy $t_s=1$ h to $t_s^*=1.25$ h.")
    P.p("*Policies.* B1 keeps every machine running; B2 is a myopic priority rule that sheds "
        "by function priority using currently available power, cooling and air (current "
        "practice); B3 is our planner restricted to electricity; B4 plans final configurations "
        "only (no transitions, no reserve); B5 plans on one expected-value forecast; B6, added "
        "after pre-registration, plans against the stress branch alone with P's objective, "
        "weights and reserve (no CVaR); P is proposed; C has a perfect forecast. All planners "
        "share horizon, re-planning rule and time limit.")
    P.p("*Protocol and statistics.* A separate simulator, sharing no code with the planners, "
        "executes every policy against the true scenario, sheds load protectively (charging, "
        "HVAC, tank refills, warm-ups, hot machines, which trip, and last the safety load) "
        "and counts trips and outage steps. 30 days are drawn in each of three regimes: "
        "nominal, severe (twice the outage rate, longer outages) and correlated (common-cause "
        "chiller trips, rebound outages); planners always use the nominal hazard model. "
        "Comparisons are paired by day (seeds 1000–1029 per regime): bootstrap CIs resample "
        "days, Wilcoxon signed-rank tests drop ties, and p-values are Holm-adjusted within "
        "each family of tests. H3 compares P with the pre-registered comparator B5 on the "
        "mean priority shortfall of the worst 10 % of the 60 out-of-sample days (paired "
        "bootstrap CI). Deviations from the pre-registered protocol are dated (Section 6).")
    P.table("Main benchmark parameters and disruption model (time step 15 min, 24-h day).", [
        ["Element", "Value"],
        ["Machine (per unit)", "8 kW hot + 22 kW at full rate; cooling 4 + 21 kW (thermal); "
                               "purge 12 kW, 2 steps; warm-up 18 kW, 3 steps"],
        ["Demand", "Family A 150, family B 120 units/step (capacity 200 each)"],
        ["Utilities", "COP₀ = 4, κ = 0.3; compressor 6.5 kW per m³/min; "
                      "diesel 0.27 L/kWh; safety base load 10 kW"],
        ["Objective", "Backlog 1 (family A) and 0.2 (family B) per unit-step; reserve "
                      "deficit 10⁵ per kWh; unserved load 10⁶ per kWh; 2 per start; grid 0.01 "
                      "per kWh; diesel 0.08 per L; terminal values in S1"],
        ["Announced", "Rationing cap 40–70 % for 8–16 h (p = 0.6); water restriction; heatwave"],
        ["Surprise", "Grid outage (mean 1.5 h), genset fails to start (p = 0.15), chiller, "
                     "compressor and network faults, late resin delivery"],
    ], widths_cm=[2.6, 9.6])
