# Supplementary Material S1
## Beyond Failure Prevention: Reserve-Constrained Operating-Mode Planning for Smart Manufacturing under Compound Utility Disruptions

This supplement gives every equation, parameter and setting needed to rebuild the planning model and the benchmark. It matches the code in `code/sose/` (`plant.py`, `model.py`, `scenarios.py`, `policies.py`, `simulator.py`) exactly. Equation numbers (1)–(7) refer to the paper.

---

### S1.1 Notation

| Symbol | Meaning | Unit |
|---|---|---|
| $n$, $k$, $p(n)$, $a(n,j)$ | tree node, its time step, parent, $j$-step ancestor | – |
| $\pi_n$ | node probability (sum of its scenarios' probabilities) | – |
| $\Delta$ | step length (0.25 h) | h |
| $f\in\{A,B\}$, $N_f$ | machine family (A priority order, B secondary), machines per family (2) | – |
| $H,U,W,O$ | number of hot, purging, warming, off machines (continuous; integer through the starts) | – |
| $s^P, s^H$ | purge starts, warm-up starts (integer) | – |
| $\lambda$ | production in machine equivalents, $0\le\lambda\le H$ | – |
| $R_{f,k}$ | machines in clean-out after a trip (known from the state) | – |
| $g, G$ | grid and genset power | kW |
| $b^+, b^-$ | battery charge, discharge | kW |
| $Q$, $A$ | chiller output, compressor output | kW (thermal), m³/min |
| $e^B, e^C, e^A, e^F, e^R$ | battery, chilled water, air receiver, diesel, resin | kWh, kWh (thermal), m³, L, kg |
| $I^f, B^f$ | finished-goods inventory and backlog | units |
| ASM, AUTO, MAN, HV | assembly on, automatic QC, manual QC, HVAC on (binary) | – |
| $u, u^C, u^A$ | unserved power, cooling, air (penalised slacks) | kW, kW, m³/min |
| $\xi^B, \xi^C$ | reserve slacks | kWh |
| $a^x_n$ | availability of resource $x$ at node $n$ (grid cap fraction, genset, chiller, make-up water, compressor, network, COP factor) | – |

### S1.2 Unit dynamics (per family $f$ and node $n$)

$$H_{f,n}=H_{f,p(n)}+s^H_{f,a(n,d_H)}-s^P_{f,n},\qquad U_{f,n}=U_{f,p(n)}+s^P_{f,n}-s^P_{f,a(n,d_P)},$$
$$W_{f,n}=W_{f,p(n)}+s^H_{f,n}-s^H_{f,a(n,d_H)},\qquad O_{f,n}=O_{f,p(n)}+s^P_{f,a(n,d_P)}+\text{(trip clean-outs ending)}-s^H_{f,n},$$
$$0\le\lambda_{f,n}\le H_{f,n}.$$

If the ancestor $a(n,d)$ lies before the root, the starts it would supply are replaced by the known completions of purges, warm-ups and clean-outs already in progress in the initial state. Without alternative modes (ablation "−modes"), $\lambda_{f,n}=H_{f,n}$.

### S1.3 Power balance and bounds

$$g_n+G_n+b^-_n-b^+_n+u_n=P^0+\sum_f\big(P^iH_{f,n}+P^v\lambda_{f,n}+P^uU_{f,n}+P^hW_{f,n}\big)+P^{asm}\mathrm{ASM}_n+P^{qa}\mathrm{AUTO}_n+P^{qm}\mathrm{MAN}_n+P^{hv}\mathrm{HV}_n+\frac{Q_n}{\mathrm{COP}_n}+\sigma A_n$$

The bounds are:
- $0\le g_n\le G^{nom}a^{grid}_n$
- $0\le G_n\le P^{gen}a^{gen}_n$
- $0\le b^\pm_n\le P^B$
- $0\le Q_n\le Q^{max}\min(a^{ch}_n,a^{w}_n)$
- $0\le A_n\le A^{max}a^{comp}_n$
- $\mathrm{AUTO}_n\le a^{net}_n$

The chiller efficiency is $\mathrm{COP}_n=\mathrm{COP}_0\,a^{copf}_n\,(1-\kappa(1-a^{w}_n))$. Every availability $a^x_n$ is exogenous (scenario data), so the balance is linear.

### S1.4 Storage balances

$$e^B_n=e^B_{p(n)}+\Delta\big(\eta b^+_n-b^-_n/\eta\big),\qquad 0\le e^B_n\le E^B_{max}$$
$$e^F_n=e^F_{p(n)}-\phi\Delta G_n,\qquad 0\le e^F_n\le E^F_{max}\quad\text{(the genset stops when diesel runs out)}$$
$$e^C_n=e^C_{p(n)}+\Delta\Big(Q_n+u^C_n-\sum_f\big(Q^iH_{f,n}+Q^v\lambda_{f,n}+Q^uU_{f,n}\big)-Q^\ell\Big),\qquad 0\le e^C_n\le E^C_{max}$$
$$e^A_n=e^A_{p(n)}+60\Delta\Big(A_n+u^A_n-a^v\sum_f\lambda_{f,n}-a^{asm}\mathrm{ASM}_n\Big),\qquad 0\le e^A_n\le E^A_{max}$$
$$e^R_n=e^R_{p(n)}-r\,U^{rate}\sum_f\lambda_{f,n}+\delta^R_n$$

At the root, $p(n)$ is replaced by the measured state. Warm-ups draw no chilled water. Here $\delta^R_n$ is the resin delivery in the scenario.

### S1.5 Downstream gating and order book

$$U^{rate}\sum_f\lambda_{f,n}\le c^{qa}\mathrm{AUTO}_n+c^{qm}\mathrm{MAN}_n,\qquad \mathrm{AUTO}_n+\mathrm{MAN}_n\le1,\qquad U^{rate}\lambda_{A,n}\le c^{asm}\mathrm{ASM}_n,$$
$$I^f_n-B^f_n=I^f_{p(n)}-B^f_{p(n)}+U^{rate}\lambda_{f,n}-d_f.$$

### S1.6 Safe-reachability reserve

The reserve is equations (3)–(6) of the paper. In parameter form:
- per remaining purge step: $P^u\Delta/\eta=3.16$ kWh of battery and $(Q^u+Q^\ell)\Delta=1.75$ kWh of chilled water;
- per remaining warm-up step: $P^h\Delta/\eta=4.74$ kWh of battery and $Q^\ell\Delta=0.25$ kWh of chilled water;
- base term: $P^0t_s^*/\eta=13.16$ kWh, with $t_s^*=\max(t_s,(d_H+d_P)\Delta)=1.25$ h.

The slacks $\xi^B_n,\xi^C_n\ge0$ cost $M_R$ per kWh at every node, without probability weighting.

### S1.7 Objective

$$\min\ \sum_n\Big[\pi_n\big(w_AB^A_n+w_BB^B_n+w_{hv}(1-\mathrm{HV}_n)+c_{sw}\textstyle\sum_f(s^P_{f,n}+s^H_{f,n})+c_g\Delta g_n+c_F\phi\Delta G_n+c_{man}\mathrm{MAN}_n\big)+M_u\Delta(u_n+u^C_n+u^A_n)+M_R(\xi^B_n+\xi^C_n)\Big]+V_{term}+\beta\,\mathrm{CVaR}_\alpha$$

The terminal value $V_{term}$ is charged at the last-stage nodes and weighted by $\pi_n$:
- storage deficits: $v_B(E^B_{max}-e^B)+v_C(E^C_{max}-e^C)+v_F(E^F_{max}-e^F)$;
- safety-stock shortfalls: $v_{IA}\,[8d_A-I^A]^+$ and $v_{IB}\,[8d_B-I^B]^+$;
- machines left cold: $c_{off}(O+0.5\,W)$.

The CVaR term is
$$\beta\Big(\zeta+\sum_s\frac{p_s}{1-\alpha}\,\big[\textstyle\sum_k w_AB^A_{n(s,k)}-\zeta\big]^+\Big).$$

### S1.8 Parameters (benchmark plant)

| Group | Parameter | Value |
|---|---|---|
| Machine (each of 4) | hot $P^i$ / full-rate extra $P^v$ / purge $P^u$ / warm-up $P^h$ | 8 / 22 / 12 / 18 kW |
| | cooling hot $Q^i$ / full-rate extra $Q^v$ / purge $Q^u$ | 4 / 21 / 6 kW (thermal) |
| | air at full rate $a^v$; output $U^{rate}$; resin $r$ | 0.5 m³/min; 100 units/step; 0.3 kg/unit |
| | purge $d_P$ / warm-up $d_H$ / trip clean-out | 2 / 3 / 8 steps |
| Cells | assembly 10 kW, 1.5 m³/min, 220 units/step; automatic QC 4 kW, 450 units/step (needs network); manual QC 1 kW, 220 units/step; HVAC 40 kW; safety base load $P^0$ 10 kW | |
| Utilities | chiller 120 kW (thermal), $\mathrm{COP}_0=4$, $\kappa=0.3$; tank 60 kWh (thermal), standing loss $Q^\ell$ 1 kW; compressor 4 m³/min, $\sigma=6.5$ kW per m³/min; receiver 4 m³ | |
| Energy | grid contract 300 kW; genset 150 kW, $\phi=0.27$ L/kWh, day tank 400 L; UPS 120 kWh, 100 kW, $\eta=0.95$; resin silo 6000 kg | |
| Demand | $d_A=150$, $d_B=120$ units/step | |
| Initial state | all machines producing; all storages full (diesel stock reduced on announced low-diesel days); resin 3000 kg; inventory A 200 and B 100 units | |
| Weights | $w_A=1$, $w_B=0.2$ per unit-step; $w_{hv}=0.3$; $c_{sw}=2$ per start; $c_g=0.01$ per kWh; $c_F=0.08$ per L; $c_{man}=2$ per step | |
| Penalties | $M_u=10^6$ per kWh unserved; $M_R=10^5$ per kWh of reserve deficit | |
| Terminal | $v_B=0.05$, $v_C=0.02$ per kWh; $v_F=0.02$ per L; $v_{IA}=0.1$, $v_{IB}=0.02$ per unit; $c_{off}=15$ per machine; safety stock 8 steps of demand | |
| Risk | $\alpha=0.8$, $\beta=0.5$ | |
| Reserve | $t_s=1$ h, raised to $t_s^*=1.25$ h by (A4) | |

### S1.9 Scenario tree and re-planning

- **Branches.** At every re-plan, $K=6$ continuations over $H=16$ steps are sampled from the nominal hazard model (seed = $100003\cdot$day seed $+\,t$). Each gets probability $0.95/K$.
- **Stress branch** (probability 0.05): the grid is lost from the next step for 12 steps (3 h), the genset fails, and the chiller, compressor and network are lost. B6 plans against this branch alone, with probability 1 and without CVaR.
- **Building the tree.** Nodes are formed by merging scenarios with identical availabilities and deliveries up to step $k$, so the number of nodes depends on how the samples coincide (the root is always shared). Non-anticipativity is enforced by assigning one set of decision variables per node. With 4 machines, the model has about 1,900 variables, about 400 of them integer.
- **Re-planning.** The controller follows the plan for up to $R=4$ steps (1 h) while the observation matches a child node. It re-solves at every mismatch, every trip, and every hour.
- **Solver.** HiGHS through `scipy.optimize.milp` (SciPy 1.18.1), with a 2-s wall-clock limit and relative gap $10^{-4}$. The best incumbent is used. If no incumbent is found, the priority rule B2 acts for that step. This never happened for P; it happened in 25 of 8,509 re-plans for B6.

### S1.10 Hazard model (truth regimes)

| | nominal (= planner belief) | severe | correlated |
|---|---|---|---|
| grid outage onsets per step | 1/120 | 2/120 | 1.5/120 |
| mean outage duration | 1.5 h | 2.5 h | 2 h |
| genset failure to start | 0.15 | 0.30 | 0.25 |
| chiller faults per step, mean duration | 1/300, 2.5 h | 2/300, 4 h | 1/300, 2.5 h |
| chiller trips with an outage / rebound outage | – | – | 0.5 / 0.4 |
| late resin delivery (probability, mean delay) | 0.25, 4 h | 0.40, 6 h | 0.25, 4 h |

Announced events (rationing cap 40–70 % for 8–16 h with probability 0.6, water restriction, heatwave doubling the outage and chiller hazards) are known to all planners. Days use seeds 1000–1029 in each regime.

### S1.11 Software

Python 3.13.5, NumPy 2.5.4, SciPy 1.18.1 (HiGHS), pandas 3.1.1. `code/experiments/run3.py` runs E2–E5; `e6_reserve_verification.py` runs E6; `e7_solver_quality.py` runs E7; `make_figures.py` regenerates every number, table and figure from the raw CSV files. The pre-registered protocol and all dated deviations are in `code/experiments/protocol.md`.
