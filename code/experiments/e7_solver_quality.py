"""E7: quality of the time-limited incumbents. Records the planning problems that the
proposed planner actually solved on six days (two per regime), samples 60 of them
and re-solves each with 2-s, 10-s and 60-s limits. Reports the objective of the
2-s incumbent relative to the best solution found, the MIP gap, and whether the
first-stage (implemented) machine decisions agree."""
import copy
import os
import sys
import time
from pathlib import Path

from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import sose.policies as pol_mod  # noqa: E402
from sose.model import PlanConfig, solve_plan  # noqa: E402
from sose.plant import default_params  # noqa: E402
from sose.scenarios import sample_truth  # noqa: E402
from sose.simulator import simulate  # noqa: E402

OUT = ROOT.parent / "results"
RECORDED = []


def recording_solve(p, st, scen, probs, cfg=PlanConfig()):
    RECORDED.append((copy.deepcopy(st), scen, probs, cfg))
    return solve_plan(p, st, scen, probs, cfg)


def first_stage(sol):
    c = sol["plan"][0]
    return tuple((f, c["fam"][f]["stop"], c["fam"][f]["start"]) for f in sorted(c["fam"])) + \
        (c["ASM"], c["QC"], c["HV"])


def resolve(i, p, st, scen, probs, cfg):
    r = {"problem": i}
    sols = {}
    for tl in (2.0, 10.0, 60.0):
        c = PlanConfig(**{**cfg.__dict__, "time_limit": tl})
        t0 = time.perf_counter()
        sol = solve_plan(p, st, scen, probs, c)
        if sol is None:
            r["failed"] = 1
            return r
        sols[tl] = sol
        r[f"obj_{tl:g}"] = sol["obj"]; r[f"gap_{tl:g}"] = sol["gap"]
        r[f"time_{tl:g}"] = time.perf_counter() - t0
        r[f"opt_{tl:g}"] = int(sol["status"] == 0)
    best = min(r["obj_2"], r["obj_10"], r["obj_60"])
    r["rel_excess_2"] = (r["obj_2"] - best) / max(abs(best), 1e-9)
    r["same_first_stage_2_60"] = int(first_stage(sols[2.0]) == first_stage(sols[60.0]))
    r["same_machines_2_60"] = int(first_stage(sols[2.0])[:2] == first_stage(sols[60.0])[:2])
    return r


def main(n=60, seed=3):
    p = default_params()
    pol_mod.solve_plan = recording_solve
    for regime, s in (("nominal", 1000), ("nominal", 1001), ("severe", 1002),
                      ("severe", 1003), ("correlated", 1004), ("correlated", 1005)):
        pol = pol_mod.make_policies(s)["P"]
        simulate(p, sample_truth(s, p.T + 40, regime), pol)
        print(regime, s, len(RECORDED), flush=True)
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(RECORDED), size=min(n, len(RECORDED)), replace=False)
    out = OUT / "e7_solver_quality.csv"
    rows = []
    # re-solves run in parallel (SOSE_WORKERS, default 3) and are saved after every
    # problem, so an interrupted run keeps its results
    workers = int(os.environ.get("SOSE_WORKERS", 3))
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(resolve, int(i), p, *RECORDED[i]) for i in idx]
        for fu in as_completed(futs):
            r = fu.result()
            rows.append(r)
            print(r, flush=True)
            pd.DataFrame(rows).to_csv(out, index=False)
    d = pd.DataFrame(rows)
    d.to_csv(out, index=False)
    print(d.describe().T.round(4).to_string())


if __name__ == "__main__":
    main()
