"""Compound-disruption scenario generator.

A scenario is a set of availability trajectories over T + pad steps:

    grid   fraction of contracted grid capacity (rationing cap x outage)
    gen    1 if the genset can run, else 0
    ch     chiller availability fraction (fault -> 0 or 0.5)
    water  cooling-tower make-up water fraction (drought restriction)
    comp   air-compressor availability fraction
    net    1 if MES / network is up
    copf   chiller COP factor (heatwave)
    delR   resin delivered at step t (kg)

Two kinds of disruption are produced, as in Guangdong-style events:
  * ANNOUNCED  (known to every planner at t = 0): orderly-power-use rationing
    caps, water restrictions, heatwave forecast.
  * SURPRISE   (revealed only when they start): grid outages, genset
    failure-to-start, chiller / compressor faults, network loss, late resin.

Surprise processes are two-state Markov chains (onset rate, mean duration).
Planners hold a BELIEF model ("train"); the truth may be drawn from a shifted
model ("severe", "correlated") to test out-of-sample robustness.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

RES = ("grid", "gen", "ch", "water", "comp", "net", "copf")


@dataclass(frozen=True)
class Hazard:
    out_rate: float = 1 / 120     # grid outage onsets per step
    out_dur: float = 6.0          # mean outage duration (steps)
    gen_fail: float = 0.15        # P(genset fails to start at an outage)
    ch_rate: float = 1 / 300
    ch_dur: float = 10.0
    comp_rate: float = 1 / 400
    comp_dur: float = 8.0
    net_rate: float = 1 / 200
    net_dur: float = 8.0
    resin_delay_p: float = 0.25   # P(a scheduled delivery is late)
    resin_delay_mean: float = 16.0
    heat_mult: float = 2.0        # hazard multiplier on outage/chiller during heatwave
    # correlation (truth-only regimes)
    p_ch_given_out: float = 0.0   # common-cause chiller trip when an outage starts
    p_rebound_out: float = 0.0    # P(second outage shortly after restoration)


BELIEF = Hazard()
REGIMES = {
    "nominal": BELIEF,
    "severe": replace(BELIEF, out_rate=2 / 120, out_dur=10.0, gen_fail=0.3,
                      ch_rate=2 / 300, ch_dur=16.0, resin_delay_p=0.4,
                      resin_delay_mean=24.0),
    "correlated": replace(BELIEF, out_rate=1.5 / 120, out_dur=8.0, gen_fail=0.25,
                          p_ch_given_out=0.5, p_rebound_out=0.4),
}

DELIVERY_STEPS = (20, 44, 68, 92)
DELIVERY_KG = 3000.0


@dataclass
class Announced:
    ration: np.ndarray            # grid cap fraction per step
    water: np.ndarray             # make-up water fraction per step
    heat: np.ndarray              # bool per step
    fuel_frac: float = 1.0


@dataclass
class Scenario:
    ann: Announced
    av: dict                      # name -> np.ndarray over T+pad
    delR: np.ndarray
    seed: int = 0
    regime: str = "nominal"
    # latent surprise-process status per step (for conditional sampling / logging)
    status: dict = field(default_factory=dict)

    def at(self, t: int) -> dict:
        return {k: float(v[t]) for k, v in self.av.items()}


def sample_announced(rng: np.random.Generator, n: int, severity: float = 1.0) -> Announced:
    ration = np.ones(n)
    water = np.ones(n)
    heat = np.zeros(n, dtype=bool)
    if rng.random() < 0.6:                                   # orderly power use notice
        cap = rng.uniform(0.4, 0.7) / severity
        cap = max(cap, 0.25)
        start = int(rng.integers(8, 40))
        dur = int(rng.integers(32, 65))
        ration[start:start + dur] = cap
    is_heat = rng.random() < 0.4
    if is_heat:
        h0 = int(rng.integers(0, 40))
        heat[h0:h0 + int(rng.integers(24, 57))] = True
    if rng.random() < (0.6 if is_heat else 0.3):            # drought make-up water restriction
        w = rng.uniform(0.4, 0.75)
        w0 = int(rng.integers(0, 48))
        water[w0:w0 + int(rng.integers(32, 97))] = w
    fuel = float(rng.uniform(0.4, 1.0))
    return Announced(ration, water, heat, fuel)


def _markov(rng, n, rate, dur, mult=None, init=False, forced=None):
    """Two-state on/off chain. Returns bool array 'active'."""
    act = np.zeros(n, dtype=bool)
    a = init
    mu = 1.0 / max(dur, 1.0)
    for t in range(n):
        if forced is not None and forced[t]:
            a = True
        elif a:
            a = rng.random() >= mu
        else:
            r = rate * (mult[t] if mult is not None else 1.0)
            a = rng.random() < r
        act[t] = a
    return act


def _resin(rng, n, hz: Hazard, t0=0, known_delay=None):
    delR = np.zeros(n)
    for td in DELIVERY_STEPS:
        if td < t0:
            continue
        late = 0
        if known_delay is not None and td in known_delay:
            late = known_delay[td]
        elif rng.random() < hz.resin_delay_p:
            late = 1 + int(rng.geometric(1.0 / hz.resin_delay_mean))
        if td + late < n:
            delR[td + late] += DELIVERY_KG
    return delR


def compose(ann: Announced, st: dict, gen_ok: np.ndarray, ch_lvl: np.ndarray,
            comp_lvl: np.ndarray, delR: np.ndarray, seed=0, regime="nominal") -> Scenario:
    n = len(ann.ration)
    av = {
        "grid": ann.ration * (~st["out"]),
        "gen": np.where(st["out"], gen_ok, 1.0).astype(float),
        "ch": np.where(st["ch"], ch_lvl, 1.0),
        "water": ann.water.copy(),
        "comp": np.where(st["comp"], comp_lvl, 1.0),
        "net": (~st["net"]).astype(float),
        "copf": np.where(ann.heat, 0.85, 1.0),
    }
    return Scenario(ann=ann, av=av, delR=delR, seed=seed, regime=regime, status=st)


def sample_truth(seed: int, n: int, regime: str = "nominal") -> Scenario:
    """Draw one 'true' scenario (used by the simulator)."""
    hz = REGIMES[regime]
    rng = np.random.default_rng(seed)
    sev = 1.25 if regime == "severe" else 1.0
    ann = sample_announced(rng, n, sev)
    mult = np.where(ann.heat, hz.heat_mult, 1.0)
    out = _markov(rng, n, hz.out_rate, hz.out_dur, mult)
    if hz.p_rebound_out > 0:                                   # sequential outages
        forced = np.zeros(n, dtype=bool)
        for t in range(1, n):
            if out[t - 1] and not out[t] and rng.random() < hz.p_rebound_out:
                s = t + int(rng.integers(2, 9))
                forced[s:s + max(2, int(rng.geometric(1 / hz.out_dur)))] = True
        out = out | forced
    # genset failure-to-start, drawn per outage episode
    gen_ok = np.ones(n)
    t = 0
    while t < n:
        if out[t]:
            e = t
            while e < n and out[e]:
                e += 1
            if rng.random() < hz.gen_fail:
                gen_ok[t:e] = 0.0
            t = e
        else:
            t += 1
    ch_forced = None
    if hz.p_ch_given_out > 0:
        ch_forced = np.zeros(n, dtype=bool)
        for t in range(n):
            if out[t] and (t == 0 or not out[t - 1]) and rng.random() < hz.p_ch_given_out:
                ch_forced[t:t + max(2, int(rng.geometric(1 / hz.ch_dur)))] = True
    ch = _markov(rng, n, hz.ch_rate, hz.ch_dur, mult, forced=ch_forced)
    comp = _markov(rng, n, hz.comp_rate, hz.comp_dur)
    net = _markov(rng, n, hz.net_rate, hz.net_dur)
    ch_lvl = np.full(n, rng.choice([0.0, 0.5]))
    comp_lvl = np.full(n, rng.choice([0.0, 0.5]))
    delR = _resin(rng, n, hz)
    st = {"out": out, "ch": ch, "comp": comp, "net": net}
    return compose(ann, st, gen_ok, ch_lvl, comp_lvl, delR, seed, regime)


# ---------------------------------------------------------------------------
# Planner-side conditional sampling (belief model, non-anticipative)
# ---------------------------------------------------------------------------
@dataclass
class Observation:
    """What a planner may know at step t: announcements + current availability +
    which deliveries are overdue."""
    t: int
    ann: Announced
    now: dict                       # availability at t
    overdue: tuple                  # delivery steps already late at t
    delivered: tuple                # delivery steps that already arrived


def observe(truth: Scenario, t: int) -> Observation:
    now = truth.at(t)
    overdue, delivered = [], []
    for td in DELIVERY_STEPS:
        if td <= t:
            arrived = truth.delR[: t + 1].sum() >= DELIVERY_KG * (1 + len(delivered)) - 1e-6
            if arrived:
                delivered.append(td)
            else:
                overdue.append(td)
    return Observation(t, truth.ann, now, tuple(overdue), tuple(delivered))


def _slice_ann(ann: Announced, t: int, H: int) -> Announced:
    def sl(a):
        out = a[t:t + H]
        if len(out) < H:
            out = np.concatenate([out, np.full(H - len(out), a[-1])])
        return out
    return Announced(sl(ann.ration), sl(ann.water), sl(ann.heat), ann.fuel_frac)


def belief_scenarios(obs: Observation, H: int, K: int, seed: int,
                     stress: bool = True, hz: Hazard = BELIEF):
    """K sampled continuations (+ optional stress branch) over steps t..t+H-1.

    Step 0 of every continuation equals the observation, so first-step decisions
    are common to all branches (non-anticipativity at the root)."""
    rng = np.random.default_rng(seed)
    ann = _slice_ann(obs.ann, obs.t, H)
    now = obs.now
    out0 = now["grid"] < 1e-9 and ann.ration[0] > 0
    ch0 = now["ch"] < 1.0 - 1e-9
    comp0 = now["comp"] < 1.0 - 1e-9
    net0 = now["net"] < 0.5
    mult = np.where(ann.heat, hz.heat_mult, 1.0)
    scen = []

    def build(out, ch, comp, net, gen_ok, delR):
        st = {"out": out, "ch": ch, "comp": comp, "net": net}
        s = compose(ann, st, gen_ok, np.full(H, now["ch"] if ch0 else 0.0),
                    np.full(H, now["comp"] if comp0 else 0.0), delR)
        for k in s.av:                       # root = observation exactly
            s.av[k][0] = now[k]
        return s

    for _ in range(K):
        out = _markov(rng, H, hz.out_rate, hz.out_dur, mult, init=out0)
        out[0] = out0
        ch = _markov(rng, H, hz.ch_rate, hz.ch_dur, mult, init=ch0); ch[0] = ch0
        comp = _markov(rng, H, hz.comp_rate, hz.comp_dur, init=comp0); comp[0] = comp0
        net = _markov(rng, H, hz.net_rate, hz.net_dur, init=net0); net[0] = net0
        gen_ok = np.ones(H)
        if out0:
            gen_ok[:] = now["gen"]
        on = np.flatnonzero(out[1:] & ~out[:-1]) + 1
        for s0 in on:
            if rng.random() < hz.gen_fail:
                e = s0
                while e < H and out[e]:
                    e += 1
                gen_ok[s0:e] = 0.0
        delR = np.zeros(H)
        for td in DELIVERY_STEPS:
            if td in obs.delivered:
                continue
            if td in obs.overdue:
                late = int(rng.geometric(1.0 / hz.resin_delay_mean))
                k = late
            else:
                k = td - obs.t
                if k < 0:
                    continue
                if k > 0 and rng.random() < hz.resin_delay_p:
                    k += 1 + int(rng.geometric(1.0 / hz.resin_delay_mean))
            if 0 < k < H:
                delR[k] += DELIVERY_KG
        scen.append(build(out, ch, comp, net, gen_ok, delR))
    probs = [1.0 / K] * K
    if stress:
        # stress branch: full outage from the next step with genset failure,
        # lasting twice the mean duration (the event the safety reserve is for)
        out = np.zeros(H, dtype=bool); out[0] = out0
        out[1:1 + int(2 * hz.out_dur)] = True
        gen_ok = np.ones(H); gen_ok[1:] = 0.0
        if out0:
            gen_ok[0] = now["gen"]
        z = np.zeros(H, dtype=bool)
        ch = z.copy(); ch[0] = ch0
        comp = z.copy(); comp[0] = comp0
        net = z.copy(); net[0] = net0
        delR = scen[0].delR.copy() if scen else np.zeros(H)
        scen.append(build(out, ch, comp, net, gen_ok, delR))
        probs = [0.95 / K] * K + [0.05]
    return scen, probs


def expected_scenario(scen, probs):
    """Single expected-value trajectory (for the deterministic baseline)."""
    s0 = scen[0]
    av = {k: sum(p * s.av[k] for s, p in zip(scen, probs)) for k in s0.av}
    delR = sum(p * s.delR for s, p in zip(scen, probs))
    return Scenario(ann=s0.ann, av=av, delR=delR)


def truth_window(truth: Scenario, t: int, H: int) -> Scenario:
    """Perfect-information window (clairvoyant planner)."""
    n = len(truth.av["grid"])
    idx = np.minimum(np.arange(t, t + H), n - 1)
    av = {k: v[idx].copy() for k, v in truth.av.items()}
    delR = truth.delR[idx].copy()
    delR[np.arange(t, t + H) >= n] = 0.0
    return Scenario(ann=_slice_ann(truth.ann, t, H), av=av, delR=delR)
