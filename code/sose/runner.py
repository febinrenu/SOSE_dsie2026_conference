"""Parallel experiment runner (one task = one policy on one truth scenario)."""
from __future__ import annotations

import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import pandas as pd

from .plant import default_params
from .policies import make_ablations, make_policies
from .scenarios import sample_truth
from .simulator import simulate

PAD = 40


def run_task(task):
    key, regime, seed, family, overrides = task
    p = default_params(**(overrides or {}))
    truth = sample_truth(seed, p.T + PAD, regime)
    pols = make_policies(seed) if family == "main" else make_ablations(seed)
    pol = pols[key]
    t0 = time.perf_counter()
    met, _ = simulate(p, truth, pol)
    met.update(policy=key, name=pol.name, regime=regime, seed=seed,
               wall=time.perf_counter() - t0, fails=getattr(pol, "stats", {}).get("fails", 0),
               **{f"ov_{k}": v for k, v in (overrides or {}).items()})
    return met


def run_all(tasks, out_csv, workers=None):
    # SOSE_WORKERS limits parallelism (memory); results already in out_csv are kept
    # and their tasks skipped, so an interrupted run can be resumed.
    workers = workers or int(os.environ.get("SOSE_WORKERS", 0)) or max(1, (os.cpu_count() or 2) - 2)
    rows = []
    if os.path.exists(out_csv) and os.environ.get("SOSE_RESUME", "1") == "1":
        prev = pd.read_csv(out_csv)
        rows = prev.to_dict("records")
        have = set(zip(prev.policy, prev.regime, prev.seed))
        ov_cols = [c for c in prev.columns if c.startswith("ov_")]
        if ov_cols:      # sweeps: identify by overrides too
            have = set(zip(prev.policy, prev.regime, prev.seed,
                           *[prev[c].map(lambda v: str(float(v))) for c in ov_cols]))

            def key(t):
                return (t[0], t[1], t[2], *[str(float((t[4] or {}).get(c[3:], float("nan"))))
                                             for c in ov_cols])
        else:
            def key(t):
                return (t[0], t[1], t[2])
        tasks = [t for t in tasks if key(t) not in have]
        print(f"  resuming: {len(rows)} done, {len(tasks)} to run", flush=True)
    done = 0
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(run_task, t) for t in tasks]
        for f in as_completed(futs):
            rows.append(f.result())
            done += 1
            if done % 20 == 0 or done == len(tasks):
                print(f"  {done}/{len(tasks)} tasks, {time.time() - t0:.0f}s", flush=True)
                pd.DataFrame(rows).to_csv(out_csv, index=False)
    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    return df
