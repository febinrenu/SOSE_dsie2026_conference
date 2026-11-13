"""Scenario-tree MILP for reserve-constrained, transition-aware mode planning.

Node-based multistage formulation: scenarios that share the same observable
history up to step k share the same decision node at k, so non-anticipativity
holds by construction. Solved with HiGHS through scipy.optimize.milp.

Configuration flags (used for baselines and ablations):
    transitions  timed purge / warm-up modes (False -> instantaneous switching)
    reserves     safe-reachability reserve constraints
    coupling     model non-electric disruptions (False -> power-only planner)
    alt_modes    ECO rate range and HOT-HOLD available (False -> run/stop only)
    cvar         CVaR term on priority shortfall
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix

from .plant import Params, PlantState


@dataclass(frozen=True)
class PlanConfig:
    transitions: bool = True
    reserves: bool = True
    coupling: bool = True
    alt_modes: bool = True
    cvar: bool = True
    time_limit: float = 2.0    # per re-plan (wall clock; incumbent used)
    node_limit: int = 0        # 0 = no node limit
    mip_gap: float = 1e-4      # effort bounded by the time limit, not by the gap


class LP:
    """Tiny sparse MILP builder."""

    def __init__(self):
        self.lb, self.ub, self.c, self.integ = [], [], [], []
        self.rows, self.cols, self.vals = [], [], []
        self.rlb, self.rub = [], []
        self.const = 0.0

    def var(self, lb=0.0, ub=np.inf, cost=0.0, integer=False):
        self.lb.append(lb); self.ub.append(ub); self.c.append(cost)
        self.integ.append(1 if integer else 0)
        return len(self.lb) - 1

    def binvar(self, cost=0.0, ub=1.0):
        return self.var(0.0, ub, cost, True)

    def add_cost(self, j, v):
        self.c[j] += v

    def con(self, terms, lb=-np.inf, ub=np.inf):
        r = len(self.rlb)
        for j, v in terms:
            if v != 0.0:
                self.rows.append(r); self.cols.append(j); self.vals.append(v)
        self.rlb.append(lb); self.rub.append(ub)

    def eq(self, terms, rhs):
        self.con(terms, rhs, rhs)

    def solve(self, time_limit=20.0, gap=0.01, node_limit=None):
        one = self.var(1.0, 1.0, self.const)   # objective offset as a fixed variable,
        self.const = 0.0                        # so HiGHS' relative gap uses the true cost
        n = len(self.lb)
        A = csr_matrix((self.vals, (self.rows, self.cols)), shape=(len(self.rlb), n))
        t0 = time.perf_counter()
        # The objective is shifted by the constant self.const so that the true cost is
        # non-negative; HiGHS' relative gap is applied to (fun + const) via the
        # absolute-gap equivalent computed on the fly.
        res = milp(np.array(self.c), constraints=LinearConstraint(A, self.rlb, self.rub),
                   integrality=np.array(self.integ), bounds=Bounds(self.lb, self.ub),
                   options={"time_limit": time_limit, "mip_rel_gap": gap, "disp": False,
                            **({"node_limit": node_limit} if node_limit else {})})
        return res, time.perf_counter() - t0


def build_tree(scen):
    """Return node list. node = dict(k, parent, members(list of scenario idx))."""
    nodes, node_of = [], [[None] * len(scen[0].av["grid"]) for _ in scen]
    H = len(scen[0].av["grid"])
    keys = sorted(scen[0].av)
    for k in range(H):
        sig_map = {}
        for s, sc in enumerate(scen):
            parent = node_of[s][k - 1] if k > 0 else -1
            sig = (parent, tuple(round(float(sc.av[x][k]), 6) for x in keys),
                   round(float(sc.delR[k]), 3) if k > 0 else 0.0)
            if sig not in sig_map:
                sig_map[sig] = len(nodes)
                nodes.append({"k": k, "parent": parent, "members": [], "s": s})
            n = sig_map[sig]
            nodes[n]["members"].append(s)
            node_of[s][k] = n
    return nodes, node_of


def solve_plan(p: Params, state: PlantState, scen, probs, cfg: PlanConfig = PlanConfig()):
    H = len(scen[0].av["grid"])
    nodes, node_of = build_tree(scen)
    lp = LP()
    M = p.machines
    dP = p.dP if cfg.transitions else 0
    dH = p.dH if cfg.transitions else 0
    V = []                         # per node variable dict
    pr = [sum(probs[s] for s in nd["members"]) for nd in nodes]

    # initial unit conditions, aggregated per product family (identical machines
    # in a family are interchangeable -> integer counts, no symmetry)
    FAM = sorted({m.family for m in M})
    NF = {f: sum(1 for m in M if m.family == f) for f in FAM}
    init = {}
    for f in FAM:
        d = dict(hot=0.0, off=0.0, purge=0.0, heat=0.0, purge_end={}, heat_end={}, trip_end={})
        for m in M:
            if m.family != f:
                continue
            mode, timer, _ = state.unit[m.name]
            if not cfg.transitions and mode in ("PURGE", "HEAT"):
                mode = "OFF" if mode == "PURGE" else "HOLD"   # planner w/o transitions
            if mode in ("PROD", "HOLD"):
                d["hot"] += 1
            elif mode == "OFF":
                d["off"] += 1
            elif mode == "PURGE":
                d["purge"] += 1; d["purge_end"][timer] = d["purge_end"].get(timer, 0) + 1
            elif mode == "HEAT":
                d["heat"] += 1; d["heat_end"][timer] = d["heat_end"].get(timer, 0) + 1
            elif mode == "TRIP":
                d["trip_end"][timer] = d["trip_end"].get(timer, 0) + 1
        init[f] = d

    def anc(n, j):
        """Ancestor of node n, j steps back (None if before root)."""
        for _ in range(j):
            n = nodes[n]["parent"]
            if n == -1:
                return None
        return n

    for n, nd in enumerate(nodes):
        k, par, w = nd["k"], nd["parent"], pr[n]
        sc = scen[nd["s"]]
        a = {x: float(sc.av[x][k]) for x in sc.av}
        if not cfg.coupling:
            for x in ("ch", "water", "comp", "net"):
                a[x] = 1.0
            a["copf"] = 1.0
        delR = float(sc.delR[k]) if k > 0 else 0.0
        cop = p.cop(a["water"], a["copf"])
        v = {}
        # ---- unit variables ----
        for f in FAM:
            u = {}
            u["sP"] = lp.var(0, NF[f], w * p.c_switch, integer=True)
            u["sH"] = lp.var(0, NF[f], w * p.c_switch, integer=True)
            u["lam"] = lp.var(0, NF[f])
            for x in ("HOT", "OFF", "PURGE", "HEAT"):
                u[x] = lp.var(0, NF[f])
            v[f] = u
        # node-level
        for x in ("ASM", "AUTO", "MAN", "HV"):
            v[x] = lp.binvar()
        lp.ub[v["AUTO"]] = a["net"]
        # SHED_HV = 1 - HV carries a positive cost (keeps the objective >= 0 so the
        # relative MIP gap is meaningful)
        lp.add_cost(v["HV"], -w * p.w_hvac); lp.const += w * p.w_hvac
        lp.add_cost(v["MAN"], w * p.c_man)
        v["grid"] = lp.var(0, p.G_nom * a["grid"], w * p.c_grid * p.DT)
        v["gen"] = lp.var(0, p.P_gen * a["gen"], w * p.c_fuel * p.phi_fuel * p.DT)
        v["ch"] = lp.var(0, p.P_B)
        v["dis"] = lp.var(0, p.P_B)
        v["eB"] = lp.var(0, p.E_B_max)
        v["eF"] = lp.var(0, p.E_F_max)
        v["Qch"] = lp.var(0, p.Q_ch_max * min(a["ch"], a["water"]))
        v["eC"] = lp.var(0, p.E_C_max)
        v["Aprod"] = lp.var(0, p.A_max * a["comp"])
        v["eA"] = lp.var(0, p.E_A_max)
        v["eR"] = lp.var(0, p.E_R_max * 2)
        for x in ("IA", "BA", "IB", "BB"):
            v[x] = lp.var(0)
        lp.add_cost(v["BA"], w * p.w_A)
        lp.add_cost(v["BB"], w * p.w_B)
        # safety slacks are penalised per node, NOT probability-weighted: the reserve
        # and power/cooling balances must hold in every branch, not in expectation
        v["uns"] = lp.var(0, cost=p.M_unserved * p.DT)
        v["uC"] = lp.var(0, cost=p.M_unserved * p.DT)
        v["uA"] = lp.var(0, cost=p.M_unserved * p.DT)
        V.append(v)

        # ---- unit dynamics (family counts) ----
        for f in FAM:
            u, ini = v[f], init[f]
            pu = V[par][f] if par >= 0 else None

            def prev(x, ini=ini, pu=pu):
                return ([(pu[x], 1.0)], 0.0) if pu is not None else ([], ini[x.lower()])

            def ended(start_key, d, ekey, u=u, f=f, ini=ini):
                if d == 0:
                    return [(u[start_key], 1.0)], 0.0
                a_n = anc(n, d)
                if a_n is not None:
                    return [(V[a_n][f][start_key], 1.0)], 0.0
                return [], float(ini[ekey].get(k, 0))

            eP_t, eP_c = ended("sP", dP, "purge_end")
            eH_t, eH_c = ended("sH", dH, "heat_end")
            eT_c = float(ini["trip_end"].get(k, 0))
            # HOT = HOT_prev + endHeat - sP
            t_, c_ = prev("HOT")
            lp.eq([(u["HOT"], 1.0), (u["sP"], 1.0)] + [(j, -1.0) for j, _ in t_] +
                  [(j, -1.0) for j, _ in eH_t], c_ + eH_c)
            # PURGE = PURGE_prev + sP - endPurge
            t_, c_ = prev("PURGE")
            if dP == 0:
                lp.ub[u["PURGE"]] = 0.0
            else:
                lp.eq([(u["PURGE"], 1.0), (u["sP"], -1.0)] + [(j, -1.0) for j, _ in t_] +
                      [(j, 1.0) for j, _ in eP_t], c_ - eP_c)
            # HEAT = HEAT_prev + sH - endHeat
            t_, c_ = prev("HEAT")
            if dH == 0:
                lp.ub[u["HEAT"]] = 0.0
            else:
                lp.eq([(u["HEAT"], 1.0), (u["sH"], -1.0)] + [(j, -1.0) for j, _ in t_] +
                      [(j, 1.0) for j, _ in eH_t], c_ - eH_c)
            # OFF = OFF_prev + endPurge + endTrip - sH
            t_, c_ = prev("OFF")
            lp.eq([(u["OFF"], 1.0), (u["sH"], 1.0)] + [(j, -1.0) for j, _ in t_] +
                  [(j, -1.0) for j, _ in eP_t], c_ + eP_c + eT_c)
            # production rate (duty cycle within the step); HOLD = hot with lam = 0
            if cfg.alt_modes:
                lp.con([(u["lam"], 1.0), (u["HOT"], -1.0)], ub=0.0)
            else:                                   # run/stop only: hot => full rate
                lp.eq([(u["lam"], 1.0), (u["HOT"], -1.0)], 0.0)
            if k == H - 1:
                lp.add_cost(u["OFF"], w * p.c_off_term)
                lp.add_cost(u["HEAT"], w * p.c_off_term * 0.5)

        units = [v[f] for f in FAM]
        famA = [v["A"]]
        famB = [v["B"]]

        # ---- power balance ----
        terms = [(v["grid"], 1), (v["gen"], 1), (v["dis"], 1), (v["ch"], -1), (v["uns"], 1)]
        for u in units:
            terms += [(u["HOT"], -p.P_idle), (u["lam"], -p.P_var),
                      (u["PURGE"], -p.P_purge), (u["HEAT"], -p.P_heat)]
        terms += [(v["ASM"], -p.P_asm), (v["AUTO"], -p.P_qc_auto), (v["MAN"], -p.P_qc_man),
                  (v["HV"], -p.P_hvac), (v["Qch"], -1.0 / cop), (v["Aprod"], -p.sigma_air)]
        lp.eq(terms, p.P_base)

        def stor(key, inflow, init_val, extra_rhs=0.0):
            t_ = [(V[par][key], -1.0)] if par >= 0 else []
            c_ = 0.0 if par >= 0 else init_val
            lp.eq([(v[key], 1.0)] + t_ + inflow, c_ + extra_rhs)

        stor("eB", [(v["ch"], -p.DT * p.eta), (v["dis"], p.DT / p.eta)], state.e_B)
        stor("eF", [(v["gen"], p.DT * p.phi_fuel)], state.e_F)
        cool = [(v["Qch"], -p.DT), (v["uC"], -p.DT)]
        for u in units:
            cool += [(u["HOT"], p.DT * p.Q_idle), (u["lam"], p.DT * p.Q_var),
                     (u["PURGE"], p.DT * p.Q_purge)]
        stor("eC", cool, state.e_C, -p.DT * p.Q_loss)
        air = [(v["Aprod"], -p.DT * 60), (v["uA"], -p.DT * 60), (v["ASM"], p.DT * 60 * p.A_asm)]
        for u in units:
            air += [(u["lam"], p.DT * 60 * p.A_var)]
        stor("eA", air, state.e_A)
        stor("eR", [(u["lam"], p.resin_per_unit * p.U) for u in units], state.e_R, delR)

        # ---- downstream gating ----
        lp.con([(u["lam"], p.U) for u in units] +
               [(v["AUTO"], -p.cap_qc_auto), (v["MAN"], -p.cap_qc_man)], ub=0.0)
        lp.con([(v["AUTO"], 1), (v["MAN"], 1)], ub=1.0)
        lp.con([(u["lam"], p.U) for u in famA] + [(v["ASM"], -p.cap_asm)], ub=0.0)

        # ---- order book ----
        for fam, I, B, d, i0, b0 in ((famA, "IA", "BA", p.d_A, state.I_A, state.B_A),
                                     (famB, "IB", "BB", p.d_B, state.I_B, state.B_B)):
            t_ = [(V[par][I], -1.0), (V[par][B], 1.0)] if par >= 0 else []
            c_ = 0.0 if par >= 0 else i0 - b0
            lp.eq([(v[I], 1.0), (v[B], -1.0)] + t_ + [(u["lam"], -p.U) for u in fam], c_ - d)

        # ---- safe-reachability reserves ----
        if cfg.reserves:
            # stored energy / chilled water at the end of step k must cover the
            # REMAINING need to bring every machine to the safe (cold) state:
            # a full purge for each hot machine, the rest of the purge for each
            # machine already purging, plus the base safety load for t_safe_base.
            eB1 = p.P_purge * p.DT / p.eta        # per remaining purge step
            # chilled water per remaining purge step, including the tank's standing
            # loss over that step (charged per machine: conservative and zero when
            # no machine needs protecting)
            eC1 = (p.Q_purge + p.Q_loss) * p.DT
            tB, tC, cB, cC = [], [], p.R_B_base, 0.0
            for f in FAM:
                # machines that are hot OR warming up (a warm-up commits the machine
                # to becoming hot without a further decision) need a full purge reserve
                for x in ("HOT", "HEAT"):
                    tB.append((v[f][x], -dP * eB1)); tC.append((v[f][x], -dP * eC1))
                for j in range(max(0, dP - 1)):
                    rem = dP - 1 - j
                    a_n = anc(n, j)
                    if a_n is not None:
                        tB.append((V[a_n][f]["sP"], -rem * eB1))
                        tC.append((V[a_n][f]["sP"], -rem * eC1))
                for r, cnt in init[f]["purge_end"].items():
                    rem = max(0, r - 1 - k)
                    cB += cnt * rem * eB1; cC += cnt * rem * eC1
                # a commanded warm-up cannot be interrupted: its REMAINING heating
                # energy must also be reserved (and the tank's standing loss over
                # those steps); without this a warm-up started on battery power can
                # complete into a hot machine that the battery can no longer purge
                hB1 = p.P_heat * p.DT / p.eta
                hC1 = p.Q_loss * p.DT
                for j in range(max(0, dH - 1)):
                    rem = dH - 1 - j
                    a_n = anc(n, j)
                    if a_n is not None:
                        tB.append((V[a_n][f]["sH"], -rem * hB1))
                        tC.append((V[a_n][f]["sH"], -rem * hC1))
                for r, cnt in init[f]["heat_end"].items():
                    rem = max(0, r - 1 - k)
                    cB += cnt * rem * hB1; cC += cnt * rem * hC1
            slB = lp.var(0, cost=p.M_reserve)
            slC = lp.var(0, cost=p.M_reserve)
            lp.con([(v["eB"], 1.0), (slB, 1.0)] + tB, lb=cB)
            lp.con([(v["eC"], 1.0), (slC, 1.0)] + tC, lb=cC)
            v["slB"], v["slC"] = slB, slC

        if k == H - 1:                       # terminal value as a (positive) deficit
            for key, val, cap in (("eB", p.v_B, p.E_B_max), ("eC", p.v_C, p.E_C_max),
                                  ("eF", p.v_F, p.E_F_max)):
                lp.add_cost(v[key], -w * val); lp.const += w * val * cap
            # finished-goods safety stock below target (all planners)
            for key, val, d in (("IA", p.v_IA, p.d_A), ("IB", p.v_IB, p.d_B)):
                gap_ = lp.var(0, cost=w * val)
                lp.con([(gap_, 1.0), (v[key], 1.0)], lb=p.ss_steps * d)

    # ---- CVaR of priority shortfall ----
    if cfg.cvar and len(scen) > 1:
        eta = lp.var(-np.inf, np.inf, p.cvar_beta)
        for s in range(len(scen)):
            xi = lp.var(0, cost=p.cvar_beta * probs[s] / (1 - p.cvar_alpha))
            lp.con([(xi, 1.0), (eta, 1.0)] +
                   [(V[node_of[s][k]]["BA"], -p.w_A) for k in range(H)], lb=0.0)

    res, dt = lp.solve(cfg.time_limit, cfg.mip_gap, cfg.node_limit)
    if res.x is None:
        return None
    x = res.x
    plan = []
    for n, nd in enumerate(nodes):
        v = V[n]
        cmd = {"fam": {f: dict(stop=int(round(x[v[f]["sP"]])), start=int(round(x[v[f]["sH"]])),
                               lam=float(max(0.0, x[v[f]["lam"]]))) for f in FAM}}
        qc = "AUTO" if x[v["AUTO"]] > 0.5 else ("MAN" if x[v["MAN"]] > 0.5 else "OFF")
        cmd.update(ASM=x[v["ASM"]] > 0.5, QC=qc, HV=x[v["HV"]] > 0.5,
                   Qch=float(x[v["Qch"]]), Aprod=float(x[v["Aprod"]]),
                   ch=float(x[v["ch"]]), dis=float(x[v["dis"]]), gen=float(x[v["gen"]]))
        plan.append(cmd)
    sl_root = (float(x[V[0]["slB"]] + x[V[0]["slC"]]) if "slB" in V[0] else 0.0)
    gap = getattr(res, "mip_gap", None)
    return {"plan": plan, "nodes": nodes, "node_of": node_of, "scen": scen,
            "obj": float(res.fun) + lp.const, "runtime": dt, "status": res.status,
            "gap": float(gap) if gap is not None else float("nan"), "slack_root": sl_root,
            "nvars": len(lp.lb), "nbin": int(sum(lp.integ)), "nrows": len(lp.rlb)}
