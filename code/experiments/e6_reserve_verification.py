"""E6: numerical verification of Proposition 1 (reserve sufficiency) and of the
simulator against hand-calculated cases. Runs in the INDEPENDENT ground-truth
simulator; no planner and no MILP are involved.

Proposition 1. If at the start of a step the stored energy and chilled water
satisfy the reserve (eq. 3) for the current machine modes, then the safe-stop law
sigma (stop every hot machine, let every warm-up finish and then stop it, shed all
loads except the safety base load, no battery charging, chiller and compressor
off) brings every machine to the safe state OFF within dH + dP steps without a
trip, and serves the safety base load for t_s*, for EVERY future availability of
grid, genset, chiller, water, compressor and network (assumptions A1-A4).

The worst case for sigma is the simultaneous loss of every external supply, so we
test exactly that from N random states (a) with the reserve satisfied, (b) with a
deficit, and (c) with the reserve of the previous implementation (run 2)
satisfied but the corrected one violated.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sose.plant import PlantState, default_params  # noqa: E402
from sose.scenarios import Announced, Scenario  # noqa: E402
from sose.simulator import simulate  # noqa: E402

OUT = ROOT.parent / "results"
HOT = ("PROD", "HOLD")


class SafeStop:
    """sigma: the admissible control law used in the proof of Proposition 1."""
    name = "sigma"

    def reset(self, p, truth):
        self.p = p

    def act(self, t, st, obs, events):
        cmd = {m.name: ("STOP" if st.unit[m.name][0] in HOT else "NONE", 0.0)
               for m in self.p.machines}
        cmd.update(ASM=False, QC="OFF", HV=False, Qch=0.0, Aprod=0.0, ch=0.0, dis=0.0)
        return cmd


def total_loss(n, fuel=0.0, partial=None):
    av = {k: np.zeros(n) for k in ("grid", "gen", "ch", "water", "comp", "net")}
    av["copf"] = np.ones(n)
    if partial is not None:                     # random partial availability
        for k, v in partial.items():
            av[k] = v
    ann = Announced(np.ones(n), np.ones(n), np.zeros(n, dtype=bool), fuel)
    return Scenario(ann, av, np.zeros(n))


def requirement(p, unit, old=False):
    """Start-of-step reserve (battery kWh, chilled water kWh_th) of eq. (3)."""
    eB1 = p.P_purge * p.DT / p.eta
    eC1 = (p.Q_purge + p.Q_loss) * p.DT
    nB = (p.P_base * 1.0 / p.eta) if old else p.R_B_base
    nC = 0.0
    for mode, timer, _ in unit.values():
        if mode in HOT:
            nB += p.dP * eB1; nC += p.dP * eC1
        elif mode == "PURGE":
            nB += timer * eB1; nC += timer * eC1
        elif mode == "HEAT":
            nB += p.dP * eB1; nC += p.dP * eC1
            if not old:
                nB += timer * p.R_B_heat_step; nC += timer * p.Q_loss * p.DT
    return nB, nC


def random_unit(rng, p):
    unit = {}
    for m in p.machines:
        mode = rng.choice(["PROD", "HOLD", "PURGE", "HEAT", "OFF"], p=[.35, .15, .15, .2, .15])
        timer = {"PURGE": int(rng.integers(1, p.dP + 1)),
                 "HEAT": int(rng.integers(1, p.dH + 1))}.get(mode, 0)
        unit[m.name] = (mode, timer, float(rng.uniform(0.2, 1.0)) if mode == "PROD" else 0.0)
    return unit


def run_case(p, unit, eB, eC, partial=None, rng=None):
    n = p.dH + p.dP + 2
    st = PlantState(unit=dict(unit), e_B=min(eB, p.E_B_max), e_C=min(eC, p.E_C_max),
                    e_A=0.0, e_F=0.0, e_R=1000.0)
    tr = total_loss(n + 40, partial=partial)
    T = int(round(p.t_safe_eff / p.DT))
    met, trace = simulate(p, tr, SafeStop(), T=max(T, p.dH + p.dP), log=True, state0=st)
    safe = all(trace[-1][m.name] == "OFF" for m in p.machines) if trace else True
    base_ok = met["blackout_steps"] == 0
    return met["trips"], base_ok, safe


def _hc(p, case, unit, eB, eC, hand, expect):
    trips, base_ok, safe = run_case(p, unit, eB, eC)
    return dict(case=case, eB=round(eB, 3), eC=round(eC, 3), hand_kWh=hand, trips=trips,
                base_served=base_ok, reached_safe=safe, expected=expect,
                as_expected=(expect == "safe") == (trips == 0 and base_ok and safe))


def hand_checks(p):
    """Analytically predictable cases (expected values computed by hand)."""
    off = {m.name: ("OFF", 0, 0.0) for m in p.machines}
    one = dict(off); one["IM1"] = ("PROD", 0, 1.0)
    nB, nC = requirement(p, one)
    # one hot machine: purge 2*12*0.25/0.95 = 6.316 kWh + base 10*1.25/0.95 = 13.158 kWh
    hand = 2 * 12 * 0.25 / 0.95 + 10 * 1.25 / 0.95
    heat = dict(off); heat["IM1"] = ("HEAT", p.dH, 0.0)
    oB, _ = requirement(p, heat, old=True)
    hB, hC = requirement(p, heat)
    four = {m.name: ("PROD", 0, 1.0) for m in p.machines}
    fB, fC = requirement(p, four)
    rows = [
        _hc(p, "1 hot machine, battery and tank exactly at reserve", one, nB, nC, hand, "safe"),
        _hc(p, "1 hot machine, battery 3 kWh short (base load lost late)", one, nB - 3, nC,
            None, "violation"),
        _hc(p, "1 hot machine, battery 15 kWh short (purge cannot finish)", one, nB - 15, nC,
            None, "violation"),
        _hc(p, "1 hot machine, tank 0.5 kWh_th short of 2*(6+1)*0.25 = 3.5", one, nB, nC - 0.5,
            2 * 7 * 0.25, "violation"),
        _hc(p, "4 hot machines, exactly at reserve", four, fB, fC,
            4 * 6.316 + 13.158, "safe"),
        _hc(p, "warm-up just started, run-2 reserve exactly met", heat, oB, hC,
            6.316 + 10 / 0.95, "violation"),
        _hc(p, "warm-up just started, corrected reserve exactly met", heat, hB, hC,
            6.316 + 3 * 18 * 0.25 / 0.95 + 13.158, "safe"),
    ]
    return pd.DataFrame(rows)


def main(N=20000, seed=7):
    p = default_params()
    rng = np.random.default_rng(seed)
    hc = hand_checks(p)
    print(hc.to_string())
    rows = []
    for i in range(N):
        unit = random_unit(rng, p)
        nB, nC = requirement(p, unit)
        oB, _ = requirement(p, unit, old=True)
        kind = rng.choice(["ok", "ok_partial", "deficit", "old_only"], p=[.4, .2, .3, .1])
        partial = None
        if kind == "ok_partial":                       # some supply comes and goes
            n = p.dH + p.dP + 50
            partial = {k: (rng.random(n) < 0.5).astype(float) * rng.uniform(0, 1)
                       for k in ("grid", "gen", "ch", "water", "comp")}
        if kind in ("ok", "ok_partial"):
            eB = nB + rng.uniform(0, 5); eC = nC + rng.uniform(0, 3)
        elif kind == "deficit":
            if rng.random() < 0.5:
                eB = nB - rng.uniform(0.5, 6); eC = nC + rng.uniform(0, 3)
            else:
                eB = nB + rng.uniform(0, 5); eC = nC - rng.uniform(0.25, 3)
        else:
            if oB >= nB - 1e-9:
                continue
            eB = rng.uniform(oB, nB); eC = nC + rng.uniform(0, 3)
        if eB < 0 or eC < 0 or eB > p.E_B_max or eC > p.E_C_max:
            continue
        trips, base_ok, safe = run_case(p, unit, eB, eC, partial)
        nonsafe = sum(1 for m, t_, _ in unit.values() if m != "OFF")
        rows.append(dict(kind=kind, nonsafe=nonsafe, trips=trips, base_ok=base_ok,
                         reached_safe=safe, eB=eB, needB=nB, eC=eC, needC=nC))
    d = pd.DataFrame(rows)
    d["violation"] = (d.trips > 0) | (~d.base_ok)
    summ = d.groupby("kind").agg(n=("trips", "size"), trips=("trips", "sum"),
                                 states_with_violation=("violation", "sum"),
                                 reached_safe=("reached_safe", "mean")).reset_index()
    # deficit states that actually have a machine to protect
    summ["violation_rate"] = summ.states_with_violation / summ.n
    print(summ.to_string())
    d.to_csv(OUT / "e6_verification_raw.csv", index=False)
    summ.to_csv(OUT / "e6_verification.csv", index=False)
    hc.to_csv(OUT / "e6_hand_checks.csv", index=False)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 20000)
