"""Run 3 (protocol deviation 4): every experiment that depends on the reserve, after
the warm-up / autonomy correction. E2/E3 (all policies incl. the robust baseline B6,
so that the new reserve-deficit and solver-gap metrics exist for all), the E4 sweeps
for P, and E5 (safety-load autonomy t_s)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sose.runner import run_all  # noqa: E402

REGIMES = ("nominal", "severe", "correlated")
SEEDS = range(1000, 1030)
OUT = ROOT.parent / "results"
SWEEPS = [{"kappa_w": 0.0}, {"kappa_w": 0.6}, {"dP": 1}, {"dP": 3},
          {"E_B_max": 84.0}, {"E_B_max": 156.0}]
AUTONOMY = [{"t_safe_base": 0.5, "enforce_a4": 0.0}, {"t_safe_base": 2.0},
            {"t_safe_base": 3.0}]

if __name__ == "__main__":
    which = sys.argv[1:] or ["e2", "e4", "e5"]
    if "e2" in which:
        main = [(k, r, s, "main", None) for r in REGIMES for s in SEEDS
                for k in ("B1", "B2", "B3", "B4", "B5", "B6", "P", "C")]
        abl = [(k, r, s, "abl", None) for r in REGIMES for s in SEEDS
               for k in ("-reserve", "-transition", "-modes")]
        tasks = sorted(main + abl, key=lambda t: (t[2], t[1], t[0]))
        print(f"E2/E3: {len(tasks)} tasks", flush=True)
        run_all(tasks, OUT / "e2_e3_raw.csv")
    if "e4" in which:
        tasks = [("P", "severe", s, "main", ov) for ov in SWEEPS for s in SEEDS]
        print(f"E4 (P): {len(tasks)} tasks", flush=True)
        run_all(tasks, OUT / "e4_sensitivity_raw.csv")
    if "e5" in which:
        tasks = [("P", "severe", s, "main", ov) for ov in AUTONOMY for s in SEEDS]
        print(f"E5: {len(tasks)} tasks", flush=True)
        run_all(tasks, OUT / "e5_autonomy_raw.csv")
    print("done", flush=True)
