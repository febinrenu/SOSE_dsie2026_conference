"""Benchmark plant: a light-industry injection-molding plant (e.g. toy / consumer
plastics) with four molding machines, an assembly cell, an in-line vision QC
station, a chiller with a chilled-water tank, an air compressor with a receiver,
a UPS battery and a diesel genset.

All numbers are ILLUSTRATIVE engineering values chosen to be of a plausible
order of magnitude for a ~250 t machine plant. They are not measurements of a
specific facility. The paper states this explicitly and reports +/-30 %
sensitivity sweeps (experiments/e4_sensitivity.py).

Units: power kW, energy kWh, thermal kW_th / kWh_th, air m3/min (free air) and
m3, resin kg, output "units" (parts), time step DT hours.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class Machine:
    name: str
    family: str          # "A" (priority customer order) or "B" (secondary)
    priority: int        # lower = more important (used by rule-based shedding/protection)


@dataclass(frozen=True)
class Params:
    DT: float = 0.25                      # h per step (15 min)
    T: int = 96                           # simulated steps (24 h)

    machines: tuple = (
        Machine("IM1", "A", 1), Machine("IM2", "A", 2),
        Machine("IM3", "B", 3), Machine("IM4", "B", 4),
    )

    # ---- injection molding machine (per machine) -------------------------
    P_idle: float = 8.0       # kW barrel heaters + controls when hot (hold or producing)
    P_var: float = 22.0       # kW extra at full rate (drives, hydraulics)
    P_purge: float = 12.0     # kW during purge / controlled cool-down
    P_heat: float = 18.0      # kW during cold warm-up
    Q_idle: float = 4.0       # kW_th throat / oil cooling when hot
    Q_var: float = 21.0       # kW_th extra mould cooling at full rate
    Q_purge: float = 6.0      # kW_th during purge
    A_var: float = 0.5        # m3/min robot picker / ejector air at full rate
    U: float = 100.0          # units per step at full rate
    rho_eco: float = 0.6      # reduced-rate (ECO) level used by the rule-based baseline
    resin_per_unit: float = 0.3   # kg per unit
    dP: int = 2               # purge + controlled stop duration (steps)
    dH: int = 3               # warm-up duration from cold (steps)
    D_trip: int = 8           # barrel clean-out after an uncontrolled stop (steps)

    # ---- downstream cells ---------------------------------------------------
    P_asm: float = 10.0       # kW assembly cell (family A only)
    A_asm: float = 1.5        # m3/min assembly pneumatics
    cap_asm: float = 220.0    # units/step
    P_qc_auto: float = 4.0    # kW automated vision QC (needs MES/network)
    cap_qc_auto: float = 450.0
    P_qc_man: float = 1.0     # kW manual sampling inspection fallback
    cap_qc_man: float = 220.0
    P_hvac: float = 40.0      # kW non-essential: office HVAC, comfort lighting
    P_base: float = 10.0      # kW safety-critical base: controls, ventilation, emergency lighting

    # ---- utilities ------------------------------------------------------------
    Q_ch_max: float = 120.0   # kW_th chiller capacity
    COP0: float = 4.0         # chiller COP at nominal heat rejection
    kappa_w: float = 0.3      # COP degradation per unit loss of cooling-tower make-up water
    E_C_max: float = 60.0     # kWh_th chilled-water tank
    Q_loss: float = 1.0       # kW_th standing tank loss
    A_max: float = 4.0        # m3/min compressor capacity
    sigma_air: float = 6.5    # kW per (m3/min) compressor specific power
    E_A_max: float = 4.0      # m3 usable receiver volume (free air)
    G_nom: float = 300.0      # kW contracted grid capacity
    P_gen: float = 150.0      # kW diesel genset
    phi_fuel: float = 0.27    # L diesel per kWh
    E_F_max: float = 400.0    # L day tank
    E_B_max: float = 120.0    # kWh UPS battery
    P_B: float = 100.0        # kW UPS power rating
    eta: float = 0.95         # one-way battery efficiency
    E_R_max: float = 6000.0   # kg resin silo

    # ---- demand ------------------------------------------------------------------
    d_A: float = 150.0        # units/step, priority customer order (family A)
    d_B: float = 120.0        # units/step, secondary (family B)

    # ---- safe-reachability reserve ---------------------------------------------
    t_safe_base: float = 1.0  # h of base safety load that must stay covered by the UPS
    enforce_a4: float = 1.0   # autonomy >= longest safe-stop sequence (Assumption A4)

    # ---- objective weights (order-of-magnitude separated priorities) -----------
    w_A: float = 1.0          # per unit of family-A backlog per step
    w_B: float = 0.2
    w_hvac: float = 0.3       # per step of shed non-essential load (F4 < F2)
    c_switch: float = 2.0     # per purge / warm-up start
    c_grid: float = 0.01      # per kWh
    c_fuel: float = 0.08      # per L
    c_man: float = 2.0        # per step of manual QC (labour)
    M_unserved: float = 1e6   # per kWh unserved (planner slack; physically a trip)
    M_reserve: float = 1e5    # per kWh(_th) of reserve deficit (soft so re-plans stay feasible)
    v_B: float = 0.05         # terminal value per kWh battery
    v_C: float = 0.02         # terminal value per kWh_th chilled water
    v_F: float = 0.02         # terminal value per L fuel
    c_off_term: float = 15.0  # terminal penalty per machine left cold (restart cost)
    ss_steps: int = 8         # finished-goods safety-stock target (steps of demand)
    v_IA: float = 0.1         # terminal value per unit of A stock below target
    v_IB: float = 0.02        # terminal value per unit of B stock below target
    cvar_alpha: float = 0.8
    cvar_beta: float = 0.5

    @property
    def R_B_unit(self) -> float:
        """kWh the UPS must hold per hot machine to complete a purge (incl. losses)."""
        return self.P_purge * self.dP * self.DT / self.eta

    @property
    def t_safe_eff(self) -> float:
        """Effective safety-load autonomy t_s* = max(t_s, (dH + dP) * DT) (Assumption A4:
        the base safety load must outlast the longest safe-stop sequence, i.e. a warm-up
        that has just started followed by a purge)."""
        if not self.enforce_a4:
            return self.t_safe_base
        return max(self.t_safe_base, (self.dH + self.dP) * self.DT)

    @property
    def R_B_base(self) -> float:
        return self.P_base * self.t_safe_eff / self.eta

    @property
    def R_B_heat_step(self) -> float:
        """kWh per remaining warm-up step (a commanded warm-up cannot be interrupted)."""
        return self.P_heat * self.DT / self.eta

    @property
    def R_C_unit(self) -> float:
        """kWh_th of chilled water per hot machine to complete a purge without the chiller."""
        return (self.Q_purge * self.dP) * self.DT

    def cop(self, water_avail: float, cop_factor: float = 1.0) -> float:
        return self.COP0 * cop_factor * (1.0 - self.kappa_w * (1.0 - water_avail))


@dataclass
class PlantState:
    """Physical state handed from the simulator to a planner."""
    unit: dict = field(default_factory=dict)     # name -> (mode, timer, lam)
    e_B: float = 120.0
    e_C: float = 60.0
    e_A: float = 4.0
    e_F: float = 400.0
    e_R: float = 3000.0
    I_A: float = 200.0
    B_A: float = 0.0
    I_B: float = 100.0
    B_B: float = 0.0


def default_params(**overrides) -> Params:
    return replace(Params(), **overrides)


def initial_state(p: Params, fuel_frac: float = 1.0) -> PlantState:
    s = PlantState(e_B=p.E_B_max, e_C=p.E_C_max, e_A=p.E_A_max,
                   e_F=p.E_F_max * fuel_frac, e_R=3000.0)
    for m in p.machines:
        s.unit[m.name] = ("PROD", 0, 1.0)
    return s
