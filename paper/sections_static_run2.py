"""Result-independent sections of the paper (introduction, related work,
formulation, set-up). Numbers that come from experiments are injected by
build_paper.py from results/numbers.json."""

TITLE = ("Beyond Failure Prevention: Reserve-Constrained Operating-Mode Planning for "
         "Smart Manufacturing under Compound Utility Disruptions")
AUTHORS = [("Febin K RENU", "", True), ("Johann Shoni GEORGE", "", False),
           ("Rishi Jayanath A", "", False), ("Adwaith SAJIKUMAR", "", False),
           ("G. Naveen SUNDAR", "", False)]
AFFILS = [("", "Department of Computer Science and Engineering, Karunya Institute of "
               "Technology and Sciences, Coimbatore, India")]
CORRESPONDING = ("Corresponding author: Febin K Renu, Department of Computer Science and "
                 "Engineering, Karunya Institute of Technology and Sciences, Karunya Nagar, "
                 "Coimbatore 641114, Tamil Nadu, India; E-mail: febink@karunya.edu.in.")
KEYWORDS = ("intelligent manufacturing, graceful degradation, operational resilience, "
            "stochastic programming, safety reserve, injection molding, power rationing")


def intro(P):
    P.h1("Introduction")
    P.p("Smart factories are usually designed for the day everything works. In late September "
        "2021, coal shortages and energy-intensity controls led Guangdong authorities and grid "
        "companies to ration industrial electricity: factories in Shenzhen, Dongguan and Shantou "
        "were told to halt production for several days per week, sometimes at short notice, and "
        "some firms fell back on diesel generators [CAIXIN2021,CNBC2021]. In August "
        "2022, a heatwave and drought cut hydropower in Sichuan, and industrial users in 19 "
        "prefecture-level areas were ordered to suspend production [CHINADAILY2022]. "
        "Such events are compound: electricity, cooling water, compressed air, connectivity and "
        "material supply degrade together, and the plant's own utilities couple them, because "
        "chillers and air compressors are themselves electrical loads.")
    P.p("For light-industry plants such as injection-molding shops producing toys and consumer "
        "goods, the decisive issue is not only how much output survives, but whether every "
        "machine can still be brought to a safe state. A hot molding machine that loses power or "
        "cooling uncontrolled leaves degraded polymer in the barrel, requiring hours of clean-out; "
        "a controlled stop (purge) instead takes tens of minutes and itself consumes electricity "
        "and cooling, and a restart from cold takes longer still. A degraded configuration that "
        "satisfies every resource constraint in steady state is therefore useless if the plant "
        "cannot reach it, or cannot leave it safely, with the energy it has stored.")
    P.p("Resilience research has reviewed such capabilities [LENG2025,TONG2025], "
        "characterised tolerable degradations [MATEI2025] and argued for designing around "
        "essential functions [NAPOLEONE2026]; ISO/IEC 9837:2026 defines resilience as the "
        "ability to provide required capability when facing adversity [ISO9837]. What is "
        "missing is an operational "
        "decision method that chooses degraded operating modes over time under uncertain, "
        "simultaneous utility disruptions while guaranteeing that a safe stop always remains "
        "reachable. This paper contributes:")
    P.bullets([
        "a linear **safe-reachability reserve** constraint that requires stored energy and "
        "chilled water to cover, at every step, the remaining resources needed to bring every "
        "hot or purging machine to its safe state, a discrete analogue of viability and "
        "barrier-function ideas [AUBIN2009,AMES2017] for timed operating-mode graphs;",
        "a transition-aware, **non-anticipative scenario-tree MILP** for operating-mode "
        "planning with coupled power, cooling, air, water, network and material constraints, "
        "made tractable for rolling-horizon use by aggregating identical machines;",
        "an open benchmark with an independent ground-truth simulator, six baselines, ablations "
        "and out-of-sample stress regimes under a pre-registered protocol.",
    ])


def related(P):
    P.h1("Related Work")
    P.p("*Manufacturing and infrastructure resilience.* Reviews organise manufacturing "
        "resilience around absorption, adaptation and recovery [LENG2025] and model "
        "resilience dynamics of smart manufacturing systems [PARHI2025,ZHANG2021]. Matei and "
        "Zhenirovskyy define resilience capacity as the set of machine-capacity degradations "
        "under which production requirements remain satisfiable and approximate it with active "
        "learning; online reconfiguration is explicitly left open [MATEI2025]. Napoleone et al. "
        "map essential functions of brownfield systems to identify minimal reconfiguration "
        "effort [NAPOLEONE2026]; reconfigurable manufacturing provides the capacity to switch "
        "[KOREN1999,KECHAGIAS2026], and infrastructure studies optimise restoration under "
        "uncertainty [LIU2027]. These "
        "works assess or design capability; none plans timed operating modes against finite "
        "stored utilities.")
    P.p("*Energy-aware production and power-system resilience.* Energy-efficient and "
        "energy-flexible production planning adapts schedules to prices and supply "
        "[GAHM2016,BANK2019], and rescheduling frameworks react to "
        "disruptions [VIEIRA2003]. Power-system resilience restores critical loads "
        "with microgrids [CHEN2016], and energy-hub models couple several carriers "
        "[GEIDL2007]. In these models loads can be shed instantly; the timed, resource-consuming "
        "path to a safe state that characterises thermal process machines is not represented.")
    P.p("*Safety and decision under uncertainty.* Supervisory control restricts discrete-event "
        "systems to safe behaviours [RAMADGE1989]; viability theory and control barrier "
        "functions keep continuous systems inside sets from which safety can be maintained "
        "[AUBIN2009,AMES2017], and automotive safety requires a minimal-risk condition after "
        "faults [ISO26262]. Multistage stochastic "
        "programming with non-anticipativity and CVaR provides the planning machinery "
        "[BIRGE2011,ROCKAFELLAR2000]. We combine these strands in one MILP for "
        "manufacturing utilities rather than proposing a new solver or resilience metric.")


def formulation(P, fig1=None, cap1=""):
    P.h1("Problem Formulation")
    P.h2("Plant, Functions and Timed Modes")
    P.p("A plant consists of families $f$ of identical machines, downstream cells (assembly, "
        "vision inspection), utilities (grid connection with a possibly rationed cap, genset "
        "with a diesel stock, UPS battery, chiller with a chilled-water tank, compressor with an "
        "air receiver) and material stock (Figure 1). Functions are prioritised: F0 safety "
        "(hard), F1 the priority customer order (family A), F2 secondary output (family B) and "
        "F4 non-essential loads such as office HVAC. Each machine follows a timed mode graph: "
        "PROD at rate $\\lambda$ and HOLD (hot, no output) are interchangeable; a controlled stop "
        "passes through PURGE for $d_P$ steps to the safe state OFF; a restart passes through "
        "HEAT for $d_H$ steps. An uncontrolled loss of power or cooling while hot or purging is "
        "a TRIP, the safety violation that F0 forbids.")
    if fig1:
        P.figure(fig1, cap1, width_cm=11.6)
    P.h2("Scenario Tree and Non-Anticipativity")
    P.p("Announced disruptions (rationing caps, water restrictions, heatwaves) are known; "
        "surprise disruptions (outages, genset failure to start, chiller, compressor and network "
        "faults, late deliveries) are sampled from a hazard model into $K$ continuations plus a "
        "low-probability stress branch. Scenarios with identical observable history up to step "
        "$k$ share one decision node $n$ with probability $\\pi_n$, parent $p(n)$ and "
        "$d$-step ancestor $a(n,d)$; decisions are therefore implementable without hindsight.")
    P.h2("Constraints")
    P.p("For each family, integer purge starts $s^P_{f,n}$ and warm-up starts $s^H_{f,n}$ "
        "drive the numbers of hot ($H$), purging ($U$), warming ($W$) and off machines, e.g.")
    P.eq(r"H_{f,n}=H_{f,p(n)}+s^{H}_{f,a(n,d_H)}-s^{P}_{f,n}\;\text{ and }\;"
         r"U_{f,n}=U_{f,p(n)}+s^{P}_{f,n}-s^{P}_{f,a(n,d_P)},")
    P.p("with production $0\\le\\lambda_{f,n}\\le H_{f,n}$ in machine equivalents (a duty cycle "
        "within the 15-min step). Grid $g_n$, genset $G_n$ and battery discharge/charge "
        "$b^-_n, b^+_n$ balance the electric load, which includes the chiller and compressor:")
    P.eq(r"g_n+G_n+b^{-}_n-b^{+}_n=P^{0}+\sum_{f}p^{\top}m_{f,n}"
         r"+Q_n/\mathrm{COP}(w_n)+\sigma A_n+L_n,")
    P.p(r"where $m_{f,n}=(H_{f,n},\lambda_{f,n},U_{f,n},W_{f,n})$ are mode counts with unit "
        "powers $p=(P^i,P^v,P^u,P^h)$, $Q_n$ is chiller output, $A_n$ compressed air, "
        "$L_n$ collects assembly, inspection and non-essential loads, $g_n$ is bounded by "
        "the (rationed) cap, and the chiller efficiency falls with restricted make-up water, "
        "$\\mathrm{COP}(w)=\\mathrm{COP}_0(1-\\kappa(1-w))$. UPS energy $e^B$, chilled water "
        "$e^C$, air, diesel and resin follow linear balances of the form "
        "$e_n=e_{p(n)}+\\Delta(\\text{inflow}_n-\\text{outflow}_n)$, and inspection, assembly "
        "and material limits bound the output. The central constraint is the safe-reachability "
        "reserve:")
    P.eq(r"e^{B}_{n}\ge\bar e\sum_{f}\left(d_P(H_{f,n}+W_{f,n})+\sum_{j=0}^{d_P-2}(d_P-1-j)"
         r"\,s^{P}_{f,a(n,j)}\right)+P^{0}t^{s}/\eta,")
    P.p(r"with $\bar e=P^u\Delta/\eta$ the energy per purge step, i.e. after every step "
        "the battery must still hold the energy to purge every hot "
        "machine and every machine already committed to becoming hot by a warm-up, finish "
        "every purge in progress and supply the safety base load $P^0$ for $t^s$. An "
        "analogous constraint protects chilled water, with the purge cooling plus the tank's "
        "standing loss per remaining purge step. Unlike steady-state feasibility, Eq. (3) "
        "makes the *path* to the safe state part of every decision. Reserve and balance "
        "constraints carry slacks so that re-planning stays feasible after unforeseen events; "
        "these are penalised at every node, not in expectation, so the reserve must hold in "
        "every branch of the tree.")
    P.h2("Objective and Solution")
    P.p("With $z_n=(B^A_n,B^B_n,h_n,s_n,u_n)$ collecting the backlogs of both families, shed "
        r"non-essential load, switching count and energy and fuel use, weighted by $\omega$, "
        "the planner minimises")
    P.eq(r"\sum_{n}\pi_n\,\omega^{\top}z_n+V_{\mathrm{term}}+\beta\,\mathrm{CVaR}_{\alpha}"
         r"\big(\sum_{k}w_A B^{A}_{n(s,k)}\big),")
    P.p("where $V_{\\mathrm{term}}$ values terminal storage and safety stock, and weights "
        "separated by orders of magnitude encode F1 > F2 > F4 "
        "[ROCKAFELLAR2000]. The model is re-solved in a rolling horizon (4 h ahead, every hour "
        "and at every observed change) with HiGHS [HUANGFU2018] under a 2-s limit per re-plan, "
        "using the best incumbent; aggregating identical machines into integer counts removes "
        "symmetry between interchangeable machines.")


def setup(P, N):
    P.h1("Experimental Set-up")
    P.p("*Benchmark.* The plant has four 250-t-class molding machines in two families, an "
        "assembly cell, vision inspection with a manual fallback when the MES is down, a "
        "120 kW (thermal) chiller with a 60 kWh (thermal) tank, a compressor with receiver, a "
        "120 kWh/100 kW UPS, a 150 kW genset and a 300 kW grid contract (Table 1). Parameter "
        "values are illustrative but of realistic magnitude [THIRIEZ2006,DOE2016]; a hot "
        "machine needs a 30-min purge and a 45-min warm-up, and a trip costs a 2-h clean-out.")
    P.table("Main benchmark parameters and disruption model (time step 15 min, 24-h day).", [
        ["Element", "Value"],
        ["Machine (per unit)", "8 kW hot + 22 kW at full rate; cooling 4 + 21 kW (thermal); "
                               "purge 12 kW, 2 steps; warm-up 18 kW, 3 steps"],
        ["Demand", "Family A 150, family B 120 units/step (capacity 200 each)"],
        ["Utilities", "COP₀ = 4, κ = 0.3; compressor 6.5 kW per m³/min; "
                      "diesel 0.27 L/kWh"],
        ["Announced", "Rationing cap 40–70 % for 8–16 h (p = 0.6); water restriction; heatwave"],
        ["Surprise", "Grid outage (mean 1.5 h), genset fails to start (p = 0.15), chiller, "
                     "compressor and network faults, late resin delivery"],
    ], widths_cm=[2.6, 9.6])
    P.p("*Policies.* B1 keeps every machine running and lets protection trip; B2 is a myopic "
        "priority rule that sheds by function priority using the currently available power "
        "(including the genset), cooling and air, i.e. current practice; B3 is our planner "
        "restricted to electricity (other disruptions ignored); B4 plans final configurations "
        "only (no timed transitions, no reserve); B5 plans on a single expected-value forecast; "
        "P is the proposed planner; C has a perfect forecast and serves as a reference. All "
        "planners share horizon, re-planning rule, time limit and objective.")
    P.p("*Protocol.* A separate simulator executes every policy against the true scenario, "
        "applies protective load shedding and counts trips; planners never grade themselves. "
        "We draw 30 scenarios in each of three regimes (90 days): nominal, severe (about twice "
        "the outage rate, longer outages) and correlated (common-cause chiller trips, rebound "
        "outages); planners always use the nominal hazard model, so the latter two are "
        "out-of-sample. The protocol, "
        "including hypotheses and tests (paired Wilcoxon signed-rank, Holm correction, "
        "bootstrap CIs), was fixed before the runs. A first complete run exposed "
        "three implementation defects in the planner's reserve (Section 6); after correcting "
        "them, all 900 runs were repeated on identical scenarios. Code, data and both runs are "
        "released with the paper.")
