"""Discrete-time plant simulator (ground truth, independent of any planner).

It executes commands under the TRUE availability with real physics:
timed purge/warm-up, storage dynamics, automatic utility control, genset/UPS
dispatch and protective load shedding. An uncontrolled stop of a hot machine
(power or cooling lost while the barrel is hot) is a SAFETY VIOLATION ("trip").
"""
from __future__ import annotations

import copy

import numpy as np

from .plant import Params, PlantState, initial_state
from .scenarios import Scenario, observe

HOT = ("PROD", "HOLD")


def _unit_power(p, mode, lam):
    if mode in HOT:
        return p.P_idle + p.P_var * lam
    return {"PURGE": p.P_purge, "HEAT": p.P_heat}.get(mode, 0.0)


def _unit_cool(p, mode, lam):
    if mode in HOT:
        return p.Q_idle + p.Q_var * lam
    return p.Q_purge if mode == "PURGE" else 0.0


def simulate(p: Params, truth: Scenario, policy, T: int | None = None, log=False,
             state0: PlantState | None = None):
    T = T or p.T
    st = copy.deepcopy(state0) if state0 is not None else initial_state(p, truth.ann.fuel_frac)
    policy.reset(p, truth)
    M = p.machines
    met = dict(trips=0, blackout_steps=0, unserved_kWh=0.0, air_fault_steps=0,
               prodA=0.0, prodB=0.0, demA=0.0, demB=0.0, backlogA_sum=0.0,
               backlogB_sum=0.0, hvac_shed_steps=0, grid_kWh=0.0, fuel_L=0.0,
               switches=0, man_qc_steps=0, min_reserve_margin=np.inf,
               resilienceA=0.0, replans=0, solve_time=0.0, max_solve=0.0,
               min_cool_margin=np.inf, deficit_steps=0, deficit_steps_any=0,
               deficit_kWh=0.0)
    trace = []
    events = {"trip": False}
    for t in range(T):
        a = truth.at(t)
        bo0 = met["blackout_steps"]
        st.e_R += float(truth.delR[t])                       # delivery at start of step
        obs = observe(truth, t)
        cmd = policy.act(t, copy.deepcopy(st), obs, events)
        events = {"trip": False}

        # ---- 1. apply mode commands -----------------------------------------
        U = {}
        for m in M:
            mode, timer, lam = st.unit[m.name]
            c, lv = cmd.get(m.name, ("NONE", 0.0))
            if mode in HOT:
                if c == "STOP":
                    mode, timer, lam = "PURGE", p.dP, 0.0
                    met["switches"] += 1
                elif c == "PROD":
                    mode, lam = "PROD", float(np.clip(lv, 0.0, 1.0))
                else:
                    mode, lam = "HOLD", 0.0
            elif mode == "OFF" and c == "START":
                mode, timer, lam = "HEAT", p.dH, 0.0
                met["switches"] += 1
            U[m.name] = [mode, timer, lam if mode == "PROD" else 0.0]

        asm_on = bool(cmd.get("ASM", True))
        qc = cmd.get("QC", "AUTO")
        hv_on = bool(cmd.get("HV", True))
        prio = sorted(M, key=lambda m: -m.priority)          # least important first

        # ---- 2. material / downstream gating --------------------------------
        def lam_of(fam=None):
            return sum(U[m.name][2] for m in M if fam is None or m.family == fam)

        if not asm_on:
            for m in M:
                if m.family == "A":
                    U[m.name][2] = 0.0
        qc_cap = (p.cap_qc_auto if (qc == "AUTO" and a["net"] > 0.5) else
                  p.cap_qc_man if qc == "MAN" else 0.0)
        caps = [("A", p.cap_asm)]
        for fam, cap in caps:
            excess = p.U * lam_of(fam) - cap
            for m in sorted([m for m in M if m.family == fam], key=lambda m: -m.priority):
                if excess <= 1e-9:
                    break
                cut = min(U[m.name][2], excess / p.U)
                U[m.name][2] -= cut
                excess -= cut * p.U
        for limit in (qc_cap, st.e_R / (p.resin_per_unit * p.U) * p.U):
            excess = p.U * lam_of() - limit
            for m in prio:
                if excess <= 1e-9:
                    break
                cut = min(U[m.name][2], excess / p.U)
                U[m.name][2] -= cut
                excess -= cut * p.U

        # ---- 3. utilities: desired outputs (automatic tank-refill control) ----
        cop = p.cop(a["water"], a["copf"])
        q_cap = p.Q_ch_max * min(a["ch"], a["water"])
        a_cap = p.A_max * a["comp"]

        def loads():
            dq = sum(_unit_cool(p, U[m.name][0], U[m.name][2]) for m in M)
            da = sum(p.A_var * U[m.name][2] for m in M) + (p.A_asm if asm_on and lam_of("A") > 0 else 0.0)
            pw = sum(_unit_power(p, U[m.name][0], U[m.name][2]) for m in M)
            return dq, da, pw

        dq, da, pw_units = loads()
        q_min = max(0.0, dq + p.Q_loss - st.e_C / p.DT)
        # planners send utility setpoints; rule-based policies use automatic
        # tank-refill control. Never below what keeps the tanks non-negative.
        q_auto = dq + p.Q_loss + (p.E_C_max - st.e_C) / p.DT
        q_des = min(q_cap, max(q_min, cmd.get("Qch", q_auto)))
        a_min = max(0.0, da - st.e_A / (60 * p.DT))
        a_auto = da + (p.E_A_max - st.e_A) / (60 * p.DT)
        a_des = min(a_cap, max(a_min, cmd.get("Aprod", a_auto)))
        q_min = min(q_min, q_cap); a_min = min(a_min, a_cap)

        # ---- 4. power dispatch with protective shedding -----------------------
        grid_cap = p.G_nom * a["grid"]
        gen_cap = min(p.P_gen * a["gen"], st.e_F / (p.phi_fuel * p.DT))
        bat_cap = min(p.P_B, st.e_B * p.eta / p.DT)
        ch_cmd = cmd.get("ch", p.P_B)
        ch_room = (p.E_B_max - st.e_B) / (p.eta * p.DT)
        charge = max(0.0, min(ch_cmd, p.P_B, ch_room))
        qc_pw = p.P_qc_auto if qc == "AUTO" else (p.P_qc_man if qc == "MAN" else 0.0)
        if qc == "MAN":
            met["man_qc_steps"] += 1
        q_use, a_use = q_des, a_des
        asm_pw = p.P_asm if asm_on else 0.0
        hv_pw = p.P_hvac if hv_on else 0.0
        supply_cap = grid_cap + gen_cap + bat_cap

        def demand():
            return (p.P_base + pw_units + asm_pw + qc_pw + hv_pw + q_use / cop +
                    p.sigma_air * a_use)

        tripped_now = []
        # curtail in order: battery charging, HVAC, tank refills, heaters, trips
        while demand() + charge > supply_cap + 1e-9:
            over = demand() + charge - supply_cap
            if charge > 0:
                charge = max(0.0, charge - over); continue
            if hv_pw > 0:
                hv_pw = 0.0; hv_on = False; continue
            if q_use > q_min + 1e-9:
                q_use = max(q_min, q_use - over * cop); continue
            if a_use > a_min + 1e-9:
                a_use = max(a_min, a_use - over / p.sigma_air); continue
            heating = [m for m in prio if U[m.name][0] == "HEAT"]
            if heating:                                   # abort warm-up (not unsafe)
                U[heating[0].name] = ["OFF", 0, 0.0]
            else:
                hot = [m for m in prio if U[m.name][0] in HOT + ("PURGE",)]
                if hot:
                    U[hot[0].name] = ["TRIP", p.D_trip, 0.0]
                    tripped_now.append(hot[0].name)
                elif asm_pw > 0:
                    asm_pw = 0.0; asm_on = False
                elif qc_pw > 0:
                    qc_pw = 0.0; qc = "OFF"
                else:
                    met["blackout_steps"] += 1
                    met["unserved_kWh"] += over * p.DT
                    break
            dq, da, pw_units = loads()
            q_min = min(q_cap, max(0.0, dq + p.Q_loss - st.e_C / p.DT))
            a_min = min(a_cap, max(0.0, da - st.e_A / (60 * p.DT)))
            q_use, a_use = min(q_use, max(q_min, q_use)), min(a_use, max(a_min, a_use))
        if not hv_on:
            met["hvac_shed_steps"] += 1

        load = demand() + charge
        g = min(grid_cap, load)
        rem = load - g
        dis1 = min(rem, bat_cap, cmd.get("dis", 0.0))
        rem -= dis1
        gen = min(rem, gen_cap)
        rem -= gen
        dis = dis1 + min(rem, bat_cap - dis1)
        rem -= min(rem, bat_cap - dis1)
        if rem > 1e-6:                                       # should not happen after shedding
            met["unserved_kWh"] += rem * p.DT
        # charge only from grid/gen surplus (no battery-to-battery)
        if dis > 1e-9 and charge > 0:
            net = min(dis, charge); dis -= net; charge -= net
        st.e_B = float(np.clip(st.e_B + p.DT * (p.eta * charge - dis / p.eta), 0, p.E_B_max))
        st.e_F = max(0.0, st.e_F - p.phi_fuel * p.DT * gen)
        met["grid_kWh"] += g * p.DT
        met["fuel_L"] += p.phi_fuel * p.DT * gen

        # ---- 5. cooling and air balances (after power) ------------------------
        dq, da, pw_units = loads()
        eC = st.e_C + p.DT * (q_use - dq - p.Q_loss)
        for m in prio:                                        # overheat -> trip
            if eC >= -1e-9:
                break
            if U[m.name][0] in HOT + ("PURGE",):
                eC += p.DT * _unit_cool(p, U[m.name][0], U[m.name][2])
                U[m.name] = ["TRIP", p.D_trip, 0.0]
                tripped_now.append(m.name)
        st.e_C = float(np.clip(eC, 0, p.E_C_max))
        dq, da, pw_units = loads()
        eA = st.e_A + 60 * p.DT * (a_use - da)
        if eA < -1e-9:
            met["air_fault_steps"] += 1
            for m in prio:                                    # air fault -> output stops
                if eA >= -1e-9:
                    break
                if U[m.name][2] > 0:
                    eA += 60 * p.DT * p.A_var * U[m.name][2]
                    U[m.name][2] = 0.0
            if eA < -1e-9 and asm_on:
                asm_on = False
                for m in M:
                    if m.family == "A":
                        U[m.name][2] = 0.0
                eA = st.e_A + 60 * p.DT * a_use - 60 * p.DT * loads()[1]
        st.e_A = float(np.clip(eA, 0, p.E_A_max))

        met["trips"] += len(tripped_now)
        if tripped_now:
            events["trip"] = True

        # ---- 6. production and order book --------------------------------------
        outA = p.U * sum(U[m.name][2] for m in M if m.family == "A")
        outB = p.U * sum(U[m.name][2] for m in M if m.family == "B")
        st.e_R = max(0.0, st.e_R - p.resin_per_unit * (outA + outB))
        netA = st.I_A - st.B_A + outA - p.d_A
        netB = st.I_B - st.B_B + outB - p.d_B
        st.I_A, st.B_A = max(netA, 0.0), max(-netA, 0.0)
        st.I_B, st.B_B = max(netB, 0.0), max(-netB, 0.0)
        met["prodA"] += outA; met["prodB"] += outB
        met["demA"] += p.d_A; met["demB"] += p.d_B
        met["backlogA_sum"] += st.B_A; met["backlogB_sum"] += st.B_B
        met["resilienceA"] += min(1.0, outA / p.d_A)

        # reserve margin (energy above what a full safe stop needs)
        # readiness: stored energy above what is still needed to reach the safe
        # state if all external supply vanished now (only meaningful while
        # external supply is present)
        # (battery: purge + remaining warm-up energy + base load for t_s*;
        #  chilled water: purge cooling + standing loss per remaining step)
        need = p.R_B_base
        needC = 0.0
        for m in M:
            mode, timer, _ = U[m.name]
            if mode in HOT:
                need += p.R_B_unit
                needC += p.dP * (p.Q_purge + p.Q_loss) * p.DT
            elif mode == "HEAT":
                need += p.R_B_unit + max(0, timer - 1) * p.R_B_heat_step
                needC += (p.dP * (p.Q_purge + p.Q_loss) + max(0, timer - 1) * p.Q_loss) * p.DT
            elif mode == "PURGE":
                need += max(0, timer - 1) * p.P_purge * p.DT / p.eta
                needC += max(0, timer - 1) * (p.Q_purge + p.Q_loss) * p.DT
        margin = st.e_B - need
        marginC = st.e_C - needC
        deficit = max(0.0, -margin) + max(0.0, -marginC)
        if deficit > 1e-6:
            met["deficit_steps_any"] += 1
        if a["grid"] > 0 or (a["gen"] > 0 and st.e_F > 0):
            met["min_reserve_margin"] = min(met["min_reserve_margin"], margin)
            met["min_cool_margin"] = min(met["min_cool_margin"], marginC)
            if deficit > 1e-6:
                met["deficit_steps"] += 1
                met["deficit_kWh"] += deficit

        # ---- 7. advance timers ---------------------------------------------------
        for m in M:
            mode, timer, lam = U[m.name]
            if mode in ("PURGE", "HEAT", "TRIP"):
                timer -= 1
                if timer <= 0:
                    mode, timer = ("HOLD", 0) if mode == "HEAT" else ("OFF", 0)
            st.unit[m.name] = (mode, timer, lam)

        if log:
            trace.append(dict(t=t, **{f"av_{k}": v for k, v in a.items()},
                              **{m.name: st.unit[m.name][0] for m in M},
                              **{f"lam_{m.name}": U[m.name][2] for m in M},
                              e_B=st.e_B, e_C=st.e_C, e_F=st.e_F, e_R=st.e_R,
                              I_A=st.I_A, B_A=st.B_A, B_B=st.B_B, outA=outA, outB=outB,
                              grid=g, gen=gen, dis=dis, charge=charge, hv=hv_on, qc=qc,
                              trips=len(tripped_now), margin=margin, marginC=marginC,
                              blackout=met["blackout_steps"] - bo0))
    met["fillA"] = 1.0 - st.B_A / met["demA"]
    met["fillB"] = 1.0 - st.B_B / met["demB"]
    met["resilienceA"] /= T
    met["endB_A"] = st.B_A
    rs = getattr(policy, "stats", {})
    met.update({k: rs.get(k, met[k]) for k in ("replans", "solve_time", "max_solve")})
    if rs.get("gaps"):
        g = np.array(rs["gaps"], dtype=float)
        met.update(gap_mean=float(np.nanmean(g)), gap_p95=float(np.nanpercentile(g, 95)),
                   gap_max=float(np.nanmax(g)), at_limit=rs.get("at_limit", 0),
                   slack_replans=rs.get("slack_replans", 0))
    return met, trace
