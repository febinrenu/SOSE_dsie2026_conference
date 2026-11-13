"""E4: sensitivity sweeps (coupling strength, transition duration, UPS size) on
the 30 'severe' scenarios for B2, B4 and P; plus solver scalability."""
import sys
import time
from dataclasses import replace
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sose.model import PlanConfig, solve_plan  # noqa: E402
from sose.plant import Machine, default_params, initial_state  # noqa: E402
from sose.runner import run_all  # noqa: E402
from sose.scenarios import belief_scenarios, observe, sample_truth  # noqa: E402

OUT = ROOT.parent / "results"
SEEDS = range(1000, 1030)
SWEEPS = [{"kappa_w": 0.0}, {"kappa_w": 0.6}, {"dP": 1}, {"dP": 3},
          {"E_B_max": 84.0}, {"E_B_max": 156.0}]


def scalability():
    rows = []
    for n_per_fam in (2, 4, 8, 16):
        f = n_per_fam / 2
        ms = tuple(Machine(f"A{i}", "A", i) for i in range(n_per_fam)) + \
            tuple(Machine(f"B{i}", "B", n_per_fam + i) for i in range(n_per_fam))
        p = default_params(machines=ms)
        p = replace(p, G_nom=p.G_nom * f, P_gen=p.P_gen * f, E_B_max=p.E_B_max * f,
                    P_B=p.P_B * f, Q_ch_max=p.Q_ch_max * f, E_C_max=p.E_C_max * f,
                    A_max=p.A_max * f, E_A_max=p.E_A_max * f, E_F_max=p.E_F_max * f,
                    cap_asm=p.cap_asm * f, cap_qc_auto=p.cap_qc_auto * f,
                    cap_qc_man=p.cap_qc_man * f, d_A=p.d_A * f, d_B=p.d_B * f,
                    P_base=p.P_base * f, P_hvac=p.P_hvac * f, E_R_max=p.E_R_max * f)
        for seed in range(1000, 1010):
            tr = sample_truth(seed, p.T + 40, "severe")
            st = initial_state(p, tr.ann.fuel_frac)
            st.e_R *= f; st.I_A *= f; st.I_B *= f
            for H, K in ((16, 6), (24, 10)):
                scen, probs = belief_scenarios(observe(tr, 24), H, K, seed)
                t0 = time.perf_counter()
                sol = solve_plan(p, st, scen, probs, PlanConfig(time_limit=10.0))
                rows.append(dict(machines=2 * n_per_fam, H=H, K=K, seed=seed,
                                 runtime=time.perf_counter() - t0, solver=sol["runtime"],
                                 status=sol["status"], nvars=sol["nvars"], nint=sol["nbin"],
                                 nrows=sol["nrows"], nodes=len(sol["nodes"])))
                print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(OUT / "e4_scalability.csv", index=False)


if __name__ == "__main__":
    tasks = [(k, "severe", s, "main", ov) for ov in SWEEPS for s in SEEDS
             for k in ("B2", "B4", "P")]
    print(f"{len(tasks)} tasks", flush=True)
    run_all(tasks, OUT / "e4_sensitivity_raw.csv")
    scalability()
    print("done", flush=True)
