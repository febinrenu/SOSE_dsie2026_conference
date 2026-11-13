"""Regenerate every figure, table and number used in the paper from results/*.csv.

Figures: vector PDF + 600-dpi PNG, Arial, >= 7 pt, grayscale-safe (markers,
line styles, hatching), sized for the 12.4 cm IOS Press type area.
"""
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from scipy import stats  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RES = ROOT.parent / "results"
FIG = RES / "figures"
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "Arial", "font.size": 7.5, "axes.titlesize": 7.5,
    "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 6.5, "axes.linewidth": 0.6, "lines.linewidth": 1.1,
    "pdf.fonttype": 42, "ps.fonttype": 42, "axes.spines.top": False,
    "axes.spines.right": False,
})
CM = 1 / 2.54
W = 12.0 * CM
ORDER = ["B1", "B2", "B3", "B4", "B5", "B6", "P", "C"]
LABEL = {"B1": "B1 No adaptation", "B2": "B2 Priority rules", "B3": "B3 Power-only",
         "B4": "B4 Final-state", "B5": "B5 Deterministic", "B6": "B6 Robust", "P": "Proposed",
         "C": "Clairvoyant"}
GRAYS = {"B1": "0.85", "B2": "0.7", "B3": "0.55", "B4": "0.4", "B5": "0.3", "B6": "0.2",
         "P": "0.0", "C": "1.0"}
HATCH = {"B1": "", "B2": "///", "B3": "", "B4": "xxx", "B5": "", "B6": "\\\\", "P": "",
         "C": "..."}
NUM = {}


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{name}.png", dpi=600, bbox_inches="tight")
    plt.close(fig)


def boot_ci(x, n=10000, seed=0, fn=np.mean):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), (n, len(x)))
    b = np.apply_along_axis(fn, 1, x[idx]) if fn is not np.mean else x[idx].mean(1)
    return float(fn(x)), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def paired(a, b, alternative="less"):
    """Wilcoxon signed-rank on paired samples a vs b + matched-pairs rank-biserial."""
    d = np.asarray(a, float) - np.asarray(b, float)
    nz = d[d != 0]
    if len(nz) == 0:
        return dict(p=1.0, rbc=0.0, n_nonzero=0)
    r = stats.wilcoxon(nz, alternative=alternative, zero_method="wilcox")
    ranks = stats.rankdata(np.abs(nz))
    rbc = (ranks[nz > 0].sum() - ranks[nz < 0].sum()) / ranks.sum()
    return dict(p=float(r.pvalue), rbc=float(rbc), n_nonzero=int(len(nz)))


def holm(pvals):
    keys = sorted(pvals, key=pvals.get)
    m, out, run = len(keys), {}, 0.0
    for i, k in enumerate(keys):
        run = max(run, min(1.0, (m - i) * pvals[k]))
        out[k] = run
    return out


# ---------------------------------------------------------------- Fig. 1
def fig_concept():
    fig = plt.figure(figsize=(W, 6.0 * CM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(-0.1, 12.1); ax.set_ylim(0, 6); ax.axis("off")
    FS = 5.6

    def box(cx, cy, w, h, text, fc="white", lw=0.6, sq=False):
        st = "square,pad=0.02" if sq else "round,pad=0.02,rounding_size=0.08"
        ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h, boxstyle=st, fc=fc,
                                    ec="black", lw=lw))
        ax.text(cx, cy, text, ha="center", va="center", fontsize=FS, linespacing=1.0)

    def arr(p0, p1, ls="-", rad=0.0):
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=6, lw=0.6,
                                     ls=ls, color="black", shrinkA=1, shrinkB=1,
                                     connectionstyle=f"arc3,rad={rad}"))

    ax.text(0.0, 5.75, "(a) Resource dependencies", fontsize=6.8, weight="bold")
    G = "0.9"
    box(0.75, 4.8, 1.3, 0.5, "Grid (capped)", G)
    box(0.75, 4.0, 1.3, 0.5, "Genset + fuel", G)
    box(0.75, 3.2, 1.3, 0.5, "UPS battery", G)
    box(2.55, 4.0, 1.0, 0.5, "Power bus")
    box(4.25, 4.8, 1.2, 0.5, "Chiller")
    box(4.25, 4.0, 1.2, 0.5, "Compressor")
    box(4.25, 2.6, 1.2, 0.75, "Machines,\nassembly,\nvision QC")
    box(6.05, 4.8, 1.1, 0.5, "CHW tank", G)
    box(6.05, 4.0, 1.1, 0.5, "Air receiver", G)
    box(2.55, 1.2, 1.45, 0.5, "Make-up water", G)
    box(4.4, 1.2, 1.35, 0.5, "Network/MES", G)
    box(6.05, 1.2, 1.1, 0.5, "Resin stock", G)
    for y in (4.8, 4.0, 3.2):
        arr((1.4, y), (2.05, 4.0))
    arr((3.05, 4.0), (3.65, 4.8)); arr((3.05, 4.0), (3.65, 4.0)); arr((3.05, 4.0), (3.65, 2.8))
    arr((4.85, 4.8), (5.5, 4.8)); arr((4.85, 4.0), (5.5, 4.0))
    arr((6.6, 4.65), (4.85, 2.9), rad=-0.55); arr((6.05, 3.75), (4.85, 2.65), rad=-0.1)
    arr((2.55, 1.45), (3.7, 4.65), ls="--", rad=-0.25)
    ax.text(2.0, 2.6, "COP falls\nwith water", fontsize=5.5, ha="center", style="italic")
    arr((4.35, 1.45), (4.3, 2.2), ls="--"); arr((6.05, 1.45), (4.85, 2.35), ls="--")

    ax.text(7.3, 5.75, "(b) Timed mode graph of a machine", fontsize=6.8, weight="bold")
    box(8.2, 4.7, 1.3, 0.5, "PROD (λ)")
    box(10.9, 4.7, 1.3, 0.5, "HOLD (hot)")
    box(10.9, 3.2, 1.5, 0.5, "PURGE 30 min", "0.82")
    box(10.9, 1.7, 1.3, 0.5, "OFF (safe)", "0.92")
    box(8.2, 1.7, 1.3, 0.5, "HEAT 45 min", "0.82")
    box(8.2, 3.2, 1.45, 0.5, "TRIP (unsafe)", lw=1.3, sq=True)
    arr((8.85, 4.8), (10.25, 4.8)); arr((10.25, 4.6), (8.85, 4.6))
    arr((10.9, 4.45), (10.9, 3.45)); arr((10.9, 2.95), (10.9, 1.95))
    arr((10.25, 1.7), (8.85, 1.7)); arr((7.7, 1.95), (7.7, 4.45))
    arr((8.4, 4.45), (8.4, 3.45), ls=":")
    arr((8.85, 3.05), (10.25, 1.85), ls=":")
    ax.text(9.55, 2.65, "clean-out\n2 h", fontsize=5.5, ha="center", style="italic")
    ax.text(7.3, 0.85, "Safe-reachability reserve: at every step the UPS energy and chilled\n"
            "water must cover the remaining purge of every hot or purging\n"
            "machine plus 1 h of safety load. Dotted: uncontrolled loss of supply.",
            fontsize=5.6, va="top")
    save(fig, "fig1_concept")


# ---------------------------------------------------------------- Fig. 2 (E0)
def fig_episode():
    tr = pd.read_csv(RES / "e0_trace.csv")
    meta = pd.read_csv(RES / "e0_meta.csv").iloc[0]
    summ = pd.read_csv(RES / "e0_summary.csv").set_index("policy")
    NUM["e0"] = {k: {c: float(summ.loc[k, c]) for c in ("trips", "fillA", "fillB",
                                                        "min_reserve_margin", "hvac_shed_steps",
                                                        "blackout_steps", "unserved_kWh")}
                 for k in summ.index}
    NUM["e0"]["t_out"] = int(meta.t_out)
    fig, axs = plt.subplots(3, 1, figsize=(W, 6.6 * CM), sharex=True,
                            gridspec_kw={"height_ratios": [0.5, 1.5, 0.8], "hspace": 0.6})
    h = lambda t: t * 0.25  # noqa: E731
    x = tr[tr.policy == "P"]
    for ax in axs:
        ax.axvspan(h(meta.t_out), h(meta.t_out + meta.dur), color="0.88", lw=0)
    axs[0].step(h(x.t), x.av_grid * 100, where="post", color="black")
    axs[0].set_ylabel("Grid cap (%)"); axs[0].set_ylim(-5, 110)
    axs[0].text(h(meta.t_out) - 0.2, 8, "surprise outage, genset fails →", fontsize=6,
                ha="right")
    axs[0].text(h(8) + 0.2, 60, "announced 50 % rationing", fontsize=6)
    sty = {"B4": dict(color="0.45", ls="--"), "P": dict(color="black", ls="-"),
           "B2": dict(color="0.6", ls=":")}
    for k in ("B2", "B4", "P"):
        y = tr[tr.policy == k]
        axs[1].plot(h(y.t), y.e_B, label=f"{LABEL[k]}: battery", **sty[k])
        need = y.e_B - y.margin
        if k in ("B4", "P"):
            axs[1].plot(h(y.t), need, lw=0.7, alpha=0.9, color=sty[k]["color"], ls="-.")
        trips = y[y.trips > 0]
        axs[1].plot(h(trips.t), trips.e_B, "kX", ms=6)
        if "blackout" in y:
            bo = y[y.blackout > 0]
            axs[1].plot(h(bo.t), np.zeros(len(bo)) - 3, "|", color=sty[k]["color"], ms=5,
                        mew=1.2)
        hot = y[["IM1", "IM2", "IM3", "IM4"]].isin(["PROD", "HOLD", "PURGE"]).sum(axis=1)
        axs[2].step(h(y.t), hot, where="post", **sty[k], label=LABEL[k])
    axs[1].plot([], [], color="0.3", ls="-.", lw=0.7, label="Required reserve (B4 / P)")
    if (tr.trips > 0).any():
        axs[1].plot([], [], "kX", ms=5, label="Trip")
    axs[1].plot([], [], "|", color="0.45", ms=5, mew=1.2, label="Safety-load outage step")
    axs[1].set_ylabel("UPS energy (kWh)")
    axs[1].legend(loc="lower left", bbox_to_anchor=(0.0, 0.99), ncol=3, frameon=False,
                  fontsize=5.8, columnspacing=1.0, handlelength=2.2)
    axs[2].set_ylabel("Hot machines"); axs[2].set_xlabel("Time (h)")
    axs[2].set_yticks([0, 2, 4]); axs[2].set_ylim(-0.3, 4.4)
    axs[2].legend(loc="lower left", bbox_to_anchor=(0.0, 0.0), ncol=3, frameon=False,
                  fontsize=5.8, columnspacing=1.0)
    axs[2].set_xlim(0, 24)
    save(fig, "fig2_episode")


# ---------------------------------------------------------------- Fig. 3 (E1)
def fig_envelope():
    env = pd.read_csv(RES / "e1_envelope.csv")
    gap = pd.read_csv(RES / "e1_compound_gap.csv")
    NUM["e1"] = gap.to_dict("records")
    from sose.plant import default_params
    p = default_params()
    fig, axs = plt.subplots(1, 2, figsize=(W, 5.0 * CM))
    for ax, kap in zip(axs, (0.3, 0.6)):
        e = env[env.kappa == kap]
        piv = e.pivot(index="w", columns="pw", values="outA")
        piv2 = e.pivot(index="w", columns="pw", values="outB")
        X, Y = np.meshgrid(piv.columns * 100, piv.index * 100)
        okA = (piv.values >= p.d_A - 1e-6).astype(float)
        okAB = ((piv.values >= p.d_A - 1e-6) & (piv2.values >= p.d_B - 1e-6)).astype(float)
        ax.contourf(X, Y, okA + okAB, levels=[-0.5, 0.5, 1.5, 2.5],
                    colors=["white", "0.82", "0.6"])
        for ok, lab in ((okA, "F1"), (okAB, "F1+F2")):
            ax.contour(X, Y, ok, levels=[0.5], colors="black", linewidths=0.8)
        for fn, ls in (("F1", "--"), ("F1+F2", ":")):
            g = gap[(gap.kappa == kap) & (gap.function == fn)].iloc[0]
            ax.plot([g.pw_min_single * 100, 100], [g.w_min_single * 100] * 2, color="black",
                    ls=ls, lw=0.8)
            ax.plot([g.pw_min_single * 100] * 2, [g.w_min_single * 100, 100], color="black",
                    ls=ls, lw=0.8)
        g1 = gap[(gap.kappa == kap) & (gap.function == "F1")].iloc[0]
        g2 = gap[(gap.kappa == kap) & (gap.function == "F1+F2")].iloc[0]
        ax.set_title(f"κ = {kap}: misclassified {g1.gap_pct_of_single:.1f} % (F1), "
                     f"{g2.gap_pct_of_single:.1f} % (F1+F2)", fontsize=6.5)
        ax.set_xlabel("Sustained electric supply (% of contract)")
        ax.set_xlim(10, 100); ax.set_ylim(10, 100)
    axs[0].set_ylabel("Make-up water (%)")
    axs[1].plot([], [], color="black", ls="--", lw=0.8, label="single-resource bound F1")
    axs[1].plot([], [], color="black", ls=":", lw=0.8, label="single-resource bound F1+F2")
    axs[1].fill_between([], [], color="0.82", label="joint: F1 only")
    axs[1].fill_between([], [], color="0.6", label="joint: F1+F2")
    fig.tight_layout()
    fig.legend(*axs[1].get_legend_handles_labels(), loc="upper center", ncol=4,
               bbox_to_anchor=(0.5, 0.0), frameon=False, fontsize=6)
    save(fig, "fig3_envelope")


# ---------------------------------------------------------------- E2/E3
def load_e2():
    df = pd.read_csv(os.environ.get("SOSE_E2_RAW", RES / "e2_e3_raw.csv"))
    npol = df.policy.nunique()
    cnt = df.groupby(["regime", "seed"]).policy.transform("nunique")
    if (cnt < npol).any():
        print(f"WARNING: dropping {int((cnt < npol).sum())} rows of incomplete days", flush=True)
        df = df[cnt == npol].copy()
    df["viol"] = df.trips + df.blackout_steps
    df["shortA"] = 1 - df.fillA
    df["shortB"] = 1 - df.fillB
    return df


def worst_decile(x):
    x = np.sort(np.asarray(x, float))[::-1]
    k = max(1, int(np.ceil(0.1 * len(x))))
    return float(x[:k].mean())


def table_e2(df):
    main = df[df.policy.isin(ORDER)]
    rows = []
    for k in ORDER:
        d = main[main.policy == k]
        if d.empty:
            continue
        v, vl, vh = boot_ci(d.viol)
        fa, fal, fah = boot_ci(d.fillA)
        fb, fbl, fbh = boot_ci(d.fillB)
        oos = d[d.regime != "nominal"]
        tr, trl, trh = boot_ci(d.trips)
        rows.append(dict(policy=k, name=LABEL[k], n=len(d), viol=v, viol_lo=vl, viol_hi=vh,
                         trips=tr, trips_lo=trl, trips_hi=trh,
                         days_trip_pct=100 * (d.trips > 0).mean(),
                         blackout=d.blackout_steps.mean(),
                         days_blackout_pct=100 * (d.blackout_steps > 0).mean(),
                         switches=d.switches.mean(),
                         any_trip_pct=100 * (d.viol > 0).mean(), fillA=fa, fillA_lo=fal,
                         fillA_hi=fah, fillB=fb, fillB_lo=fbl, fillB_hi=fbh,
                         worstA_oos=worst_decile(oos.shortA),
                         hvac_h=(d.hvac_shed_steps * 0.25).mean(), fuel=d.fuel_L.mean(),
                         readiness=d.min_reserve_margin.replace(np.inf, np.nan).median(),
                         solve_mean=(d.solve_time / d.replans.replace(0, np.nan)).mean(),
                         solve_max=d.max_solve.max(), replans=d.replans.mean(),
                         fails=d.get("fails", pd.Series(0)).sum(),
                         outage_steps=d.blackout_steps.mean(),
                         deficit_steps=d.get("deficit_steps", pd.Series(np.nan)).mean(),
                         days_deficit_pct=100 * (d.get("deficit_steps", pd.Series(np.nan)) > 0).mean(),
                         worstA_all=1 - worst_decile(d.shortA),
                         fillA_p10=float(np.percentile(d.fillA, 10)),
                         trips_p90=float(np.percentile(d.trips, 90)),
                         trips_median=float(d.trips.median()), trips_max=float(d.trips.max()),
                         gap_mean=d.get("gap_mean", pd.Series(np.nan)).mean(),
                         gap_p95=d.get("gap_p95", pd.Series(np.nan)).mean(),
                         at_limit_pct=100 * (d.get("at_limit", pd.Series(np.nan)).sum() /
                                             max(1, d.replans.sum())),
                         slack_pct=100 * (d.get("slack_replans", pd.Series(np.nan)).sum() /
                                          max(1, d.replans.sum()))))
    t = pd.DataFrame(rows)
    t.to_csv(RES / "table_e2.csv", index=False)
    by = main.groupby(["regime", "policy"]).agg(viol=("viol", "mean"), fillA=("fillA", "mean"),
                                                fillB=("fillB", "mean"),
                                                trips=("trips", "mean"),
                                                outage_days=("blackout_steps",
                                                             lambda s: (s > 0).mean()),
                                                any=("viol", lambda s: (s > 0).mean()))
    by.reset_index().to_csv(RES / "table_e2_by_regime.csv", index=False)
    NUM["e2"] = t.set_index("policy").to_dict("index")
    NUM["e2_by_regime"] = by.reset_index().to_dict("records")
    return t


def tests(df):
    piv = {k: df[df.policy == k].set_index(["regime", "seed"]).sort_index() for k in ORDER}
    df = df.copy()
    P = piv["P"]
    res = {}
    pv = {}
    base_keys = [k for k in ("B1", "B2", "B3", "B4", "B5", "B6") if not piv[k].empty]
    for k in base_keys:
        b = piv[k].loc[P.index]
        res[k] = {"viol": paired(P.viol, b.viol, "less"),
                  "viol2": paired(P.viol, b.viol, "two-sided"),
                  "trips2": paired(P.trips, b.trips, "two-sided"),
                  "blackout2": paired(P.blackout_steps, b.blackout_steps, "two-sided"),
                  "shortA": paired(P.shortA, b.shortA, "two-sided"),
                  "shortB": paired(P.shortB, b.shortB, "two-sided")}
        pv[k] = res[k]["viol"]["p"]
    adj = holm(pv)
    for k in adj:
        res[k]["viol"]["p_holm"] = adj[k]
    # Holm within each family of comparisons (one metric, all baselines)
    for met in ("trips2", "blackout2", "shortA", "shortB"):
        a2 = holm({k: res[k][met]["p"] for k in base_keys})
        for k in a2:
            res[k][met]["p_holm"] = a2[k]
    # per-regime trips P vs B4 and P vs B2 (n = 30 each)
    res["by_regime"] = {}
    for r in ("nominal", "severe", "correlated"):
        sel = P.index.get_level_values(0) == r
        res["by_regime"][r] = {k: dict(
            trips=paired(P[sel].trips, piv[k].loc[P.index][sel].trips, "two-sided"),
            shortA=paired(P[sel].shortA, piv[k].loc[P.index][sel].shortA, "two-sided"),
            shortB=paired(P[sel].shortB, piv[k].loc[P.index][sel].shortB, "two-sided"))
            for k in ("B2", "B4", "B6") if not piv[k].empty}
    # H3: worst decile shortfall, P vs B5, out of sample
    oos = P.index.get_level_values(0) != "nominal"
    a, b = P[oos].shortA.values, piv["B5"].loc[P.index][oos].shortA.values
    rng = np.random.default_rng(1)
    diffs = []
    for _ in range(10000):
        i = rng.integers(0, len(a), len(a))
        diffs.append(worst_decile(a[i]) - worst_decile(b[i]))
    res["H3"] = dict(P=worst_decile(a), B5=worst_decile(b), diff=worst_decile(a) - worst_decile(b),
                     ci=[float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))],
                     wilcoxon=paired(a, b, "less"))
    NUM["tests"] = res
    return res


def fig_e2(df):
    main = df[df.policy.isin(ORDER)]
    regs = ["nominal", "severe", "correlated"]
    fig, axs = plt.subplots(1, 3, figsize=(W, 5.0 * CM))
    xs = np.arange(len(ORDER))
    for j, (col, lab) in enumerate((("trips", "Machine trips per day"),
                                    ("shortA", "Family-A shortfall (1 − fill)"),
                                    ("shortB", "Family-B shortfall (1 − fill)"))):
        ax = axs[j]
        wdt = 0.26
        for i, r in enumerate(regs):
            m, lo, hi = [], [], []
            for k in ORDER:
                d = main[(main.policy == k) & (main.regime == r)][col]
                c = boot_ci(d) if len(d) else (np.nan,) * 3
                m.append(c[0]); lo.append(c[0] - c[1]); hi.append(c[2] - c[0])
            ax.bar(xs + (i - 1) * wdt, m, wdt, yerr=[lo, hi], capsize=1.2,
                   color=["white", "0.65", "0.25"][i], edgecolor="black", lw=0.4,
                   error_kw=dict(lw=0.5), label=r)
        ax.set_xticks(xs); ax.set_xticklabels(ORDER, fontsize=6.5)
        ax.set_title(lab, fontsize=7)
    axs[0].legend(frameon=False, fontsize=6)
    fig.tight_layout()
    save(fig, "fig4_policies")


def pareto_mask(t, cols_max=("fillA", "fillB"), cols_min=("trips", "days_blackout_pct")):
    X = np.c_[[t[c].values for c in cols_max]].T
    Y = np.c_[[t[c].values for c in cols_min]].T
    keep = []
    for i in range(len(t)):
        dom = False
        for j in range(len(t)):
            if i == j:
                continue
            ge = np.all(X[j] >= X[i] - 1e-12) and np.all(Y[j] <= Y[i] + 1e-12)
            gt = np.any(X[j] > X[i] + 1e-12) or np.any(Y[j] < Y[i] - 1e-12)
            if ge and gt:
                dom = True
                break
        keep.append(not dom)
    return np.array(keep)


OFFS = {"B2": (-4, -2), "B3": (-7, -2), "B4": (4, 1), "B5": (4, -6), "B6": (4, -2),
        "P": (4, -2)}


def fig_results(df, t):
    """(a) trips by regime, (b) output trade-off with Pareto set, (c) autonomy t_s."""
    fig, axs = plt.subplots(1, 3, figsize=(W, 4.9 * CM),
                            gridspec_kw=dict(width_ratios=[1.25, 1.0, 1.0]))
    regs = ["nominal", "severe", "correlated"]
    keys = [k for k in ("B2", "B3", "B4", "B5", "B6", "P") if k in set(df.policy)]
    xs = np.arange(len(keys)); wdt = 0.27
    ax = axs[0]
    for i, r in enumerate(regs):
        m, lo, hi = [], [], []
        for k in keys:
            d = df[(df.policy == k) & (df.regime == r)].trips
            c = boot_ci(d)
            m.append(c[0]); lo.append(c[0] - c[1]); hi.append(c[2] - c[0])
        ax.bar(xs + (i - 1) * wdt, m, wdt, yerr=[lo, hi], capsize=1.0,
               color=["white", "0.65", "0.25"][i], edgecolor="black", lw=0.4,
               error_kw=dict(lw=0.5), label=r)
    ax.set_xticks(xs); ax.set_xticklabels(keys, fontsize=6.5)
    ax.legend(frameon=False, fontsize=5.6, loc="upper right", ncol=1, handlelength=1.0,
              handletextpad=0.3)
    ax.set_title("(a) Trips per day", fontsize=7)
    # (b) trade-off
    ax = axs[1]
    tt = t[t.policy.isin([k for k in ORDER if k not in ("B1", "C")])].reset_index(drop=True)
    pm = pareto_mask(tt)
    for i, r in tt.iterrows():
        ax.scatter(r.fillB, r.fillA, s=10 + 25 * min(r.trips, 3), marker="o",
                   facecolor="black" if pm[i] else "white", edgecolor="black", lw=0.6,
                   zorder=3)
        off = OFFS.get(r.policy, (3, 2))
        ax.annotate(f"{r.policy} ({r.trips:.2f})", (r.fillB, r.fillA), fontsize=5.6,
                    xytext=off, textcoords="offset points",
                    ha="right" if off[0] < 0 else "left")
    c = t[t.policy == "C"].iloc[0]
    ax.scatter(c.fillB, c.fillA, marker="*", s=30, color="0.4", zorder=3)
    ax.annotate("C", (c.fillB, c.fillA), fontsize=5.6, xytext=(3, -6), textcoords="offset points")
    ax.set_xlabel("Fill B"); ax.set_ylabel("Fill A")
    ax.set_title("(b) Output trade-off", fontsize=7)
    ax.margins(x=0.25, y=0.15)
    # (c) autonomy
    ax = axs[2]
    e5 = NUM.get("e5")
    if e5:
        e = pd.DataFrame(e5).sort_values("ts")
        xl = [("0.5*" if not r.a4 else f"{r.ts:g}") for r in e.itertuples()]
        x = np.arange(len(e))
        ax.plot(x, e.fillA, "o-", color="black", ms=3, label="fill A")
        ax.plot(x, e.fillB, "s--", color="0.4", ms=3, label="fill B")
        ax.plot(x, e.outage_days, "^:", color="black", ms=3, label="outage days")
        ax.plot(x, e.trip_days, "v-.", color="0.55", ms=3, label="trip days")
        ax.set_xticks(x); ax.set_xticklabels(xl)
        ax.set_xlabel("Safety-load autonomy $t_s$ (h)"); ax.set_ylim(-0.03, 1.03)
        ax.legend(frameon=False, fontsize=5.6, loc="center right")
    ax.set_title("(c) Severe days, proposed", fontsize=7)
    fig.tight_layout(w_pad=0.6)
    save(fig, "fig3_results")


def run_summary(name):
    f = RES / f"e2_e3_raw_{name}.csv"
    if not f.exists():
        return
    d = pd.read_csv(f)
    d["viol"] = d.trips + d.blackout_steps
    g = d.groupby("policy").agg(viol=("viol", "mean"), any=("viol", lambda s: (s > 0).mean()),
                                trips=("trips", "mean"), trip_days=("trips", lambda s: (s > 0).mean()),
                                outage_days=("blackout_steps", lambda s: (s > 0).mean()),
                                fillA=("fillA", "mean"), fillB=("fillB", "mean"))
    g.reset_index().to_csv(RES / f"table_{name}.csv", index=False)
    NUM[name] = g.to_dict("index")


def e5_summary():
    f = RES / "e5_autonomy_raw.csv"
    if not f.exists():
        return
    d = pd.read_csv(f)
    base = load_e2()
    base = base[(base.regime == "severe") & (base.policy == "P")].copy()
    base["ov_t_safe_base"] = 1.0
    d = pd.concat([d, base], ignore_index=True)
    d["a4"] = d.get("ov_enforce_a4", pd.Series(np.nan, index=d.index)).fillna(1.0) > 0
    p = __import__("sose.plant", fromlist=["default_params"]).default_params
    rows = []
    for (ts, a4), g in d.groupby(["ov_t_safe_base", "a4"]):
        eff = p(t_safe_base=ts, enforce_a4=float(a4)).t_safe_eff
        rows.append(dict(ts=eff, ts_nominal=ts, a4=bool(a4), n=len(g), trips=g.trips.mean(),
                         trip_days=(g.trips > 0).mean(),
                         outage_days=(g.blackout_steps > 0).mean(),
                         outage_steps=g.blackout_steps.mean(), fillA=g.fillA.mean(),
                         fillB=g.fillB.mean(), R_B_base=p(t_safe_base=ts,
                                                          enforce_a4=float(a4)).R_B_base))
    NUM["e5"] = rows
    pd.DataFrame(rows).to_csv(RES / "table_e5.csv", index=False)


def e6_e7_summary():
    f = RES / "e6_verification.csv"
    if f.exists():
        NUM["e6"] = pd.read_csv(f).set_index("kind").to_dict("index")
        NUM["e6_hand"] = pd.read_csv(RES / "e6_hand_checks.csv").to_dict("records")
    f = RES / "e7_solver_quality.csv"
    if f.exists():
        q = pd.read_csv(f)
        NUM["e7"] = dict(n=len(q), excess_median=float(q.rel_excess_2.median()),
                         excess_p90=float(q.rel_excess_2.quantile(0.9)),
                         excess_max=float(q.rel_excess_2.max()),
                         same_first=float(q.same_first_stage_2_60.mean()),
                         same_machines=float(q.same_machines_2_60.mean()),
                         opt60=float(q.opt_60.mean()), opt2=float(q.opt_2.mean()),
                         gap2_median=float(q.gap_2.median()), gap60_median=float(q.gap_60.median()))


def table_ablation(df):
    full = df[df.policy == "P"].set_index(["regime", "seed"]).sort_index()
    m = {"-reserve": "-reserve", "-transition": "-transition", "-modes": "-modes",
         "-coupling": "B3", "-tree": "B5"}

    def row(lab, d, p_t=np.nan, p_o=np.nan, p_v=np.nan):
        return dict(variant=lab, viol=d.viol.mean(), trips=d.trips.mean(),
                    days_trip_pct=100 * (d.trips > 0).mean(),
                    outage_steps=d.blackout_steps.mean(),
                    days_outage_pct=100 * (d.blackout_steps > 0).mean(),
                    deficit_steps=d.get("deficit_steps", pd.Series(np.nan)).mean(),
                    fillA=d.fillA.mean(), fillB=d.fillB.mean(), worstA=worst_decile(d.shortA),
                    p_trips=p_t, p_outage=p_o, p_viol=p_v)
    rows = [row("Full (proposed)", full)]
    for lab, key in m.items():
        d = df[df.policy == key].set_index(["regime", "seed"]).sort_index()
        if d.empty:
            continue
        d = d.loc[full.index]
        rows.append(row(lab, d, paired(full.trips, d.trips, "less")["p"],
                        paired(full.blackout_steps, d.blackout_steps, "less")["p"],
                        paired(full.viol, d.viol, "less")["p"]))
    t = pd.DataFrame(rows)
    for col in ("p_trips", "p_outage", "p_viol"):
        ps = {i: v for i, v in t[col].items() if v == v}
        adj = holm(ps)
        t[col + "_holm"] = [adj.get(i, np.nan) for i in t.index]
    t.to_csv(RES / "table_ablation.csv", index=False)
    NUM["ablation"] = t.to_dict("records")
    return t


def sens():
    f = RES / "e4_sensitivity_raw.csv"
    if not f.exists():
        return
    df = pd.read_csv(f)
    df["viol"] = df.trips + df.blackout_steps
    ov = [c for c in df.columns if c.startswith("ov_")]
    df["setting"] = df[ov].apply(lambda r: ", ".join(f"{c[3:]}={r[c]:g}" for c in ov
                                                      if pd.notna(r[c])), axis=1)
    rows = []
    base = load_e2()
    base = base[(base.regime == "severe") & base.policy.isin(["B2", "B4", "P"])].copy()
    base["setting"] = "baseline (κ=0.3, dP=2, E_B=120)"
    allx = pd.concat([base, df], ignore_index=True)
    for (s, k), d in allx.groupby(["setting", "policy"]):
        v, lo, hi = boot_ci(d.viol)
        rows.append(dict(setting=s, policy=k, viol=v, lo=lo, hi=hi, fillA=d.fillA.mean(),
                         fillB=d.fillB.mean(), n=len(d)))
    t = pd.DataFrame(rows)
    t.to_csv(RES / "table_sensitivity.csv", index=False)
    NUM["sens"] = t.to_dict("records")
    sp = df[df.policy == "P"]
    bad = sp[sp.deficit_steps > 0]
    NUM["sens_P"] = dict(days=int(len(sp)), deficit_days=int(len(bad)),
                         trips=int(sp.trips.sum()),
                         settings=sorted(bad.setting.unique().tolist()),
                         max_cool_deficit=float(-sp.min_cool_margin.min()))
    sc = RES / "e4_scalability.csv"
    if sc.exists():
        s = pd.read_csv(sc)
        g = s.groupby(["machines", "H", "K"]).agg(runtime=("solver", "median"),
                                                 rt_max=("solver", "max"),
                                                 nvars=("nvars", "median"),
                                                 nint=("nint", "median"),
                                                 opt=("status", lambda x: (x == 0).mean()))
        g.reset_index().to_csv(RES / "table_scalability.csv", index=False)
        NUM["scal"] = g.reset_index().to_dict("records")


def run1_summary():
    """Summary of the first (defective-planner) run, reported for transparency."""
    f = RES / "e2_e3_raw_run1.csv"
    if not f.exists():
        return
    d = pd.read_csv(f)
    d["viol"] = d.trips + d.blackout_steps
    g = d.groupby("policy").agg(viol=("viol", "mean"), any=("viol", lambda s: (s > 0).mean()),
                                fillA=("fillA", "mean"), fillB=("fillB", "mean"))
    g.reset_index().to_csv(RES / "table_run1.csv", index=False)
    NUM["run1"] = g.to_dict("index")


if __name__ == "__main__":
    fig_concept()
    run_summary("run1")
    run_summary("run2")
    if (RES / "e0_trace.csv").exists():
        fig_episode()
    if (RES / "e1_envelope.csv").exists():
        fig_envelope()
    if (RES / "e2_e3_raw.csv").exists():
        df = load_e2()
        t = table_e2(df)
        print(t.round(3).to_string())
        tests(df)
        e5_summary()
        fig_results(df[df.policy.isin(ORDER)], t)
        print(table_ablation(df).round(3).to_string())
        sens()
    e6_e7_summary()
    (RES / "numbers.json").write_text(json.dumps(NUM, indent=1, default=float))
    print("figures + numbers.json written")
