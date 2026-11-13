"""E1: steady-state safe operating envelope over (sustained electric supply, make-up
water) and the compound gap versus independent single-resource assessment."""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sose.plant import default_params  # noqa: E402

OUT = ROOT.parent / "results"


def max_output(p, pw, w, chiller=1.0, comp=1.0):
    """Max sustainable (A, B) output [units/step] with non-essential load shed.
    Lexicographic: family A first, then B. Enumerates hot-machine counts."""
    cop = p.cop(w)
    nA_max = sum(m.family == "A" for m in p.machines)
    nB_max = sum(m.family == "B" for m in p.machines)
    best = (0.0, 0.0)
    for nA, nB in itertools.product(range(nA_max + 1), range(nB_max + 1)):
        asm = 1.0 if nA > 0 else 0.0
        n = nA + nB
        # variables lamA, lamB ; maximise 1e3*lamA + lamB
        c = [-1e3, -1.0]
        kq = p.Q_var
        A_ub, b_ub = [], []
        # power
        A_ub.append([p.P_var + kq / cop + p.sigma_air * p.A_var] * 2)
        b_ub.append(p.G_nom * pw - (p.P_base + p.P_qc_auto + p.P_asm * asm + p.P_idle * n
                                     + (p.Q_loss + p.Q_idle * n) / cop + p.sigma_air * p.A_asm * asm))
        # cooling
        A_ub.append([kq, kq]); b_ub.append(p.Q_ch_max * min(w, chiller) - p.Q_loss - p.Q_idle * n)
        # air
        A_ub.append([p.A_var, p.A_var]); b_ub.append(p.A_max * comp - p.A_asm * asm)
        # QC
        A_ub.append([p.U, p.U]); b_ub.append(p.cap_qc_auto)
        A_ub.append([p.U, 0.0]); b_ub.append(p.cap_asm * asm)
        if min(b_ub[:3]) < -1e-9:
            continue                                   # cannot even keep these machines hot
        r = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=[(0, nA), (0, nB)], method="highs")
        if r.status == 0:
            out = (p.U * r.x[0], p.U * r.x[1])
            if out[0] > best[0] + 1e-6 or (abs(out[0] - best[0]) < 1e-6 and out[1] > best[1]):
                best = out
    return best


def envelope(p, grid):
    rows = []
    for pw in grid:
        for w in grid:
            a, b = max_output(p, pw, w)
            rows.append(dict(pw=pw, w=w, outA=a, outB=b))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    grid = np.round(np.linspace(0.1, 1.0, 91), 3)
    res = []
    frames = []
    for kappa in (0.0, 0.3, 0.6):
        p = default_params(kappa_w=kappa)
        df = envelope(p, grid)
        df["kappa"] = kappa
        frames.append(df)
        for thrA, label in ((p.d_A, "F1"), ):
            ok = df.outA >= thrA - 1e-6
            okp = {pw: bool((df[(df.pw == pw) & (df.w == 1.0)].outA >= thrA - 1e-6).iloc[0]) for pw in grid}
            okw = {w: bool((df[(df.w == w) & (df.pw == 1.0)].outA >= thrA - 1e-6).iloc[0]) for w in grid}
            single = df.apply(lambda r: okp[r.pw] and okw[r.w], axis=1)
            gap = (single & ~ok).sum()
            res.append(dict(kappa=kappa, function=label, single_ok=int(single.sum()),
                            joint_ok=int(ok.sum()), misclassified=int(gap),
                            gap_pct_of_single=100 * gap / max(1, single.sum()),
                            gap_pct_of_space=100 * gap / len(df),
                            pw_min_single=min(k for k, v in okp.items() if v),
                            w_min_single=min(k for k, v in okw.items() if v)))
        # both families at demand
        ok2 = (df.outA >= p.d_A - 1e-6) & (df.outB >= p.d_B - 1e-6)
        okp2 = {pw: bool(ok2[(df.pw == pw) & (df.w == 1.0)].iloc[0]) for pw in grid}
        okw2 = {w: bool(ok2[(df.w == w) & (df.pw == 1.0)].iloc[0]) for w in grid}
        single2 = df.apply(lambda r: okp2[r.pw] and okw2[r.w], axis=1)
        gap2 = (single2 & ~ok2).sum()
        res.append(dict(kappa=kappa, function="F1+F2", single_ok=int(single2.sum()),
                        joint_ok=int(ok2.sum()), misclassified=int(gap2),
                        gap_pct_of_single=100 * gap2 / max(1, single2.sum()),
                        gap_pct_of_space=100 * gap2 / len(df),
                        pw_min_single=min(k for k, v in okp2.items() if v),
                        w_min_single=min(k for k, v in okw2.items() if v)))
    pd.concat(frames).to_csv(OUT / "e1_envelope.csv", index=False)
    pd.DataFrame(res).to_csv(OUT / "e1_compound_gap.csv", index=False)
    print(pd.DataFrame(res).to_string())
