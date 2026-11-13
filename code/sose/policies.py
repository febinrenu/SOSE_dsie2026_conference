"""Operating policies compared in the experiments.

B1 NoAdapt         keep everything running; protection trips decide
B2 GreedyPriority  myopic multi-resource priority shedding (current practice)
MILP policies      rolling-horizon scenario-tree planner with config flags:
   B3 power-only    (coupling=False)
   B4 final-state   (transitions=False, reserves=False)
   B5 deterministic (single expected-value trajectory)
   P  proposed      (all ingredients)
   C  clairvoyant   (perfect forecast of the true scenario; upper bound)
"""
from __future__ import annotations

import numpy as np

from .model import PlanConfig, solve_plan
from .plant import Params
from .scenarios import belief_scenarios, expected_scenario, truth_window

HOT = ("PROD", "HOLD")


def family_to_machines(p, st, plan):
    """Translate a family-level plan (stop/start counts, total rate) into
    per-machine commands given the machines' current states."""
    cmd = {k: v for k, v in plan.items() if k != "fam"}
    for f, fp in plan["fam"].items():
        ms = sorted([m for m in p.machines if m.family == f], key=lambda m: m.priority)
        hot = [m for m in ms if st.unit[m.name][0] in HOT]
        off = [m for m in ms if st.unit[m.name][0] == "OFF"]
        stop = set(m.name for m in hot[::-1][:fp["stop"]])
        start = set(m.name for m in off[:fp["start"]])
        lam = fp["lam"]
        for m in ms:
            if m.name in stop:
                cmd[m.name] = ("STOP", 0.0)
            elif m.name in start:
                cmd[m.name] = ("START", 0.0)
            elif st.unit[m.name][0] in HOT:
                r = min(1.0, lam)
                lam -= r
                cmd[m.name] = ("PROD", r) if r > 1e-3 else ("HOLD", 0.0)
            else:
                cmd[m.name] = ("NONE", 0.0)
    return cmd


class NoAdapt:
    name = "B1 No adaptation"

    def reset(self, p, truth):
        self.p = p
        self.stats = {}

    def act(self, t, st, obs, events):
        cmd = {}
        for m in self.p.machines:
            mode = st.unit[m.name][0]
            cmd[m.name] = ("START", 0) if mode == "OFF" else ("PROD", 1.0)
        cmd.update(ASM=True, QC="AUTO", HV=True)
        return cmd


class GreedyPriority:
    """Rule-based priority load shedding using the CURRENT availability of all
    resources (power incl. genset, cooling, air, network), without look-ahead
    or stored-energy reserves."""
    name = "B2 Priority rules"

    def reset(self, p, truth):
        self.p = p
        self.stats = {}

    def act(self, t, st, obs, events):
        p, a = self.p, obs.now
        cop = p.cop(a["water"], a["copf"])
        gen_ok = a["gen"] > 0 and st.e_F > p.phi_fuel * p.DT * 10
        P = p.G_nom * a["grid"] + (p.P_gen if gen_ok else 0.0) - p.P_base
        Q = p.Q_ch_max * min(a["ch"], a["water"]) - p.Q_loss
        A = p.A_max * a["comp"]
        qc = "AUTO" if a["net"] > 0.5 else "MAN"
        P -= p.P_qc_auto if qc == "AUTO" else p.P_qc_man
        qcap = p.cap_qc_auto if qc == "AUTO" else p.cap_qc_man
        resin = st.e_R
        cmd = {}
        asm = False
        out_tot = 0.0
        for m in sorted(p.machines, key=lambda m: m.priority):
            mode = st.unit[m.name][0]
            if mode not in HOT:
                # restart only if a full-rate run would fit comfortably
                need = p.P_heat
                if mode == "OFF" and P - need > p.P_idle + p.P_var and Q > p.Q_idle + p.Q_var:
                    cmd[m.name] = ("START", 0)
                    P -= need
                else:
                    cmd[m.name] = ("NONE", 0)
                continue
            extra_asm = (p.P_asm + p.sigma_air * p.A_asm) if (m.family == "A" and not asm) else 0.0
            extra_air = p.A_asm if (m.family == "A" and not asm) else 0.0
            chosen = None
            for lam in (1.0, p.rho_eco):
                pw = p.P_idle + p.P_var * lam + (p.Q_idle + p.Q_var * lam) / cop \
                    + p.sigma_air * p.A_var * lam + extra_asm
                q = p.Q_idle + p.Q_var * lam
                ar = p.A_var * lam + extra_air
                units = p.U * lam
                if (pw <= P and q <= Q and ar <= A and out_tot + units <= qcap
                        and resin >= p.resin_per_unit * units
                        and (m.family != "A" or True)):
                    chosen = lam
                    P -= pw; Q -= q; A -= ar; out_tot += units
                    resin -= p.resin_per_unit * units
                    if m.family == "A":
                        asm = True
                    break
            if chosen is not None:
                cmd[m.name] = ("PROD", chosen)
            else:
                pw = p.P_idle + p.Q_idle / cop
                if pw <= P and p.Q_idle <= Q:
                    cmd[m.name] = ("HOLD", 0)
                    P -= pw; Q -= p.Q_idle
                else:
                    cmd[m.name] = ("STOP", 0)
                    P -= p.P_purge + p.Q_purge / cop; Q -= p.Q_purge
        hv = P >= p.P_hvac
        cmd.update(ASM=asm, QC=qc, HV=hv)
        return cmd


class MILPPolicy:
    def __init__(self, name, cfg: PlanConfig = PlanConfig(), mode="tree", H=16, K=6,
                 R=4, seed=0):
        self.name, self.cfg, self.mode = name, cfg, mode
        self.H, self.K, self.R, self.seed = H, K, R, seed

    def reset(self, p: Params, truth):
        self.p, self.truth = p, truth
        self.sol, self.t0, self.node, self.prev = None, None, None, None
        self.stats = {"replans": 0, "solve_time": 0.0, "max_solve": 0.0, "fails": 0,
                      "gaps": [], "at_limit": 0, "slack_replans": 0}

    def _scenarios(self, t, obs):
        if self.mode == "clairvoyant":
            return [truth_window(self.truth, t, self.H)], [1.0]
        scen, probs = belief_scenarios(obs, self.H, self.K,
                                       seed=self.seed * 100003 + t,
                                       stress=(self.cfg.reserves or self.mode == "tree"
                                               or self.mode == "robust"))
        if self.mode == "deterministic":
            return [expected_scenario(scen, probs)], [1.0]
        if self.mode == "robust":                 # plan against the stress branch only
            return [scen[-1]], [1.0]
        return scen, probs

    def _match(self, t, obs):
        """Follow the plan if the observation matches a child of the current node."""
        if self.sol is None:
            return None
        j = t - self.t0
        if j >= self.R or j >= self.H:
            return None
        nodes, scen = self.sol["nodes"], self.sol["scen"]
        if j == 0:
            return 0
        kids = self.sol["children"].get(self.node, [])
        if self.mode == "deterministic":
            return kids[0] if kids else None
        for n in kids:
            sc = scen[nodes[n]["s"]]
            if all(abs(sc.av[x][j] - obs.now[x]) < 1e-6 for x in sc.av):
                return n
        return None

    def act(self, t, st, obs, events):
        changed = self.prev is not None and any(
            abs(obs.now[x] - self.prev[x]) > 1e-9 for x in obs.now)
        self.prev = dict(obs.now)
        n = None if (events.get("trip") or changed) else self._match(t, obs)
        if n is None:
            scen, probs = self._scenarios(t, obs)
            sol = solve_plan(self.p, st, scen, probs, self.cfg)
            self.stats["replans"] += 1
            if sol is None:
                self.stats["fails"] += 1
                return GreedyPriority.act(self._fallback(), t, st, obs, events)
            self.stats["solve_time"] += sol["runtime"]
            self.stats["max_solve"] = max(self.stats["max_solve"], sol["runtime"])
            self.stats["gaps"].append(sol.get("gap", float("nan")))
            self.stats["at_limit"] += int(sol["runtime"] >= 0.98 * self.cfg.time_limit)
            self.stats["slack_replans"] += int(sol.get("slack_root", 0.0) > 1e-4)
            ch = {}
            for i, nd in enumerate(sol["nodes"]):
                if nd["parent"] >= 0:
                    ch.setdefault(nd["parent"], []).append(i)
            sol["children"] = ch
            self.sol, self.t0, n = sol, t, 0
        self.node = n
        return family_to_machines(self.p, st, self.sol["plan"][n])

    def _fallback(self):
        g = GreedyPriority()
        g.reset(self.p, None)
        return g


def make_policies(seed=0, H=16, K=6, R=4):
    return {
        "B1": NoAdapt(),
        "B2": GreedyPriority(),
        "B3": MILPPolicy("B3 Power-only planner", PlanConfig(coupling=False), "tree", H, K, R, seed),
        "B4": MILPPolicy("B4 Final-state planner", PlanConfig(transitions=False, reserves=False),
                         "tree", H, K, R, seed),
        "B5": MILPPolicy("B5 Deterministic planner", PlanConfig(cvar=False), "deterministic",
                         H, K, R, seed),
        "P": MILPPolicy("Proposed", PlanConfig(), "tree", H, K, R, seed),
        "C": MILPPolicy("Clairvoyant", PlanConfig(cvar=False), "clairvoyant", H, K, R, seed),
        "B6": MILPPolicy("B6 Robust worst-case planner", PlanConfig(cvar=False), "robust",
                         H, K, R, seed),
    }


def make_ablations(seed=0, H=16, K=6, R=4):
    return {
        "P": MILPPolicy("Full", PlanConfig(), "tree", H, K, R, seed),
        "-reserve": MILPPolicy("- reserves", PlanConfig(reserves=False), "tree", H, K, R, seed),
        "-transition": MILPPolicy("- timed transitions", PlanConfig(transitions=False), "tree",
                                  H, K, R, seed),
        "-coupling": MILPPolicy("- utility coupling", PlanConfig(coupling=False), "tree",
                                H, K, R, seed),
        "-modes": MILPPolicy("- alternative modes", PlanConfig(alt_modes=False), "tree",
                             H, K, R, seed),
        "-tree": MILPPolicy("- scenario tree", PlanConfig(cvar=False), "deterministic",
                            H, K, R, seed),
    }
