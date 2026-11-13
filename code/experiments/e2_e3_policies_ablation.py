"""E2 policy comparison and E3 ablations on 90 truth scenarios (see protocol.md)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sose.runner import run_all  # noqa: E402

REGIMES = ("nominal", "severe", "correlated")
SEEDS = range(1000, 1030)
OUT = ROOT.parent / "results"

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    main = [(k, r, s, "main", None) for r in REGIMES for s in SEEDS
            for k in ("B1", "B2", "B3", "B4", "B5", "P", "C")]
    abl = [(k, r, s, "abl", None) for r in REGIMES for s in SEEDS
           for k in ("-reserve", "-transition", "-modes")]
    # interleave so expensive tasks spread across workers
    tasks = sorted(main + abl, key=lambda t: (t[2], t[1], t[0]))
    print(f"{len(tasks)} tasks", flush=True)
    run_all(tasks, OUT / "e2_e3_raw.csv")
    print("done", flush=True)
