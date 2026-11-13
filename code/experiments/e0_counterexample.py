"""E0: illustrative episode (worked counterexample).

Announced orderly-power-use cap of 50 % from 02:00 to 18:00 and low diesel
stock. Step 1 runs the final-state planner (B4) WITHOUT any outage and finds the
moment of its lowest readiness margin. Step 2 places a SURPRISE 3-h grid outage
(genset fails to start) at that moment and compares B2, B4 and P.
The outage time is chosen deliberately to illustrate the mechanism; the
statistical comparison with random outage times is E2.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sose.plant import default_params  # noqa: E402
from sose.policies import make_policies  # noqa: E402
from sose.scenarios import Announced, DELIVERY_KG, DELIVERY_STEPS, compose  # noqa: E402
from sose.simulator import simulate  # noqa: E402

OUT = ROOT.parent / "results"


def episode(n=136, out_start=None, dur=12):
    ration = np.ones(n); ration[8:72] = 0.5
    ann = Announced(ration=ration, water=np.ones(n), heat=np.zeros(n, bool), fuel_frac=0.2)
    out = np.zeros(n, bool)
    gen_ok = np.ones(n)
    if out_start is not None:
        out[out_start:out_start + dur] = True
        gen_ok[out_start:out_start + dur] = 0.0
    z = np.zeros(n, bool)
    delR = np.zeros(n)
    for td in DELIVERY_STEPS:
        delR[td] = DELIVERY_KG
    st = {"out": out, "ch": z, "comp": z.copy(), "net": z.copy()}
    return compose(ann, st, gen_ok, np.zeros(n), np.zeros(n), delR, seed=7)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    p = default_params()
    _, base = simulate(p, episode(), make_policies(seed=7)["B4"], log=True)
    base = pd.DataFrame(base)
    cand = base[(base.t >= 8) & (base.t < 72)]
    t_out = int(cand.loc[cand.margin.idxmin(), "t"]) + 1
    print("B4 min readiness margin without outage:", round(cand.margin.min(), 2),
          "at t =", t_out - 1, "-> outage starts at t =", t_out, flush=True)
    tr = episode(out_start=t_out)
    pols = make_policies(seed=7)
    rows, traces = [], []
    for key in ("B2", "B4", "P"):
        met, tr_log = simulate(p, tr, pols[key], log=True)
        met["policy"] = key
        rows.append(met)
        df = pd.DataFrame(tr_log); df["policy"] = key
        traces.append(df)
        print(key, {k: round(met[k], 3) for k in ("trips", "fillA", "fillB", "fuel_L",
                                                   "hvac_shed_steps", "min_reserve_margin")},
              flush=True)
    pd.DataFrame(rows).to_csv(OUT / "e0_summary.csv", index=False)
    pd.concat(traces).to_csv(OUT / "e0_trace.csv", index=False)
    print("reserve requirement full plant (kWh):", 4 * p.R_B_unit + p.R_B_base)
    pd.DataFrame([{"t_out": t_out, "dur": 12}]).to_csv(OUT / "e0_meta.csv", index=False)
