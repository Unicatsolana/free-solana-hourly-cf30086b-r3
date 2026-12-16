#!/usr/bin/env python3
"""Faithful local replica of e2 main.py economics + parameter axes for e3.

Dev: 136 bars, warmup 64 (history only), trading seq 64..135.
Rolling: 65 cold-start 72-bar windows, start 0..64, no pre-history.
Fills at next bar open, 5bps adverse slippage, 10bps fee, constant-product
impact from o_depth/c_depth (quote units /1e6 = dollars). Flatten at last
close less slip/fee/impact; flatten not counted as a trade.
"""
import gzip, json, os, statistics

KIT = os.path.expanduser(
    "~/workspace/makefun-kit-solana-dec18/"
    "u-kestrel-forge-free-solana-hourly-cf30086b-kit")
SYMS = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]
BARS = {}
for s in SYMS:
    with gzip.open(f"{KIT}/dataset/bars/{s}.ndjson.gz", "rt") as f:
        BARS[s] = [json.loads(l) for l in f]
N = len(BARS[SYMS[0]])
FEE = 0.0010
SLIP = 0.0005
C = {s: [float(b["c"]) for b in BARS[s]] for s in SYMS}
O = {s: [float(b["o"]) for b in BARS[s]] for s in SYMS}
H = {s: [float(b["h"]) for b in BARS[s]] for s in SYMS}
L = {s: [float(b["l"]) for b in BARS[s]] for s in SYMS}
OD = {s: [[float(d) / 1e6 for d in b.get("o_depth", [])] for b in BARS[s]]
      for s in SYMS}
CD = {s: [[float(d) / 1e6 for d in b.get("c_depth", [])] for b in BARS[s]]
      for s in SYMS}

# e2 shipped parameters
BASE = dict(
    seat=0.249, seat_deep=None, seat_fast=None, seat_mom=None,
    deep_lb=24, deep_trig=-0.055, deep_tp=0.027, deep_stop=-0.030,
    deep_hold=20, deep_cd=1,
    fast_lb=8, fast_trig=-0.030, fast_tp=0.0345, fast_stop=-0.060,
    fast_hold=28, fast_cd=0,
    mom_lb=12, mom_trig=0.045, mom_tp=0.011, mom_stop=-0.015,
    mom_hold=14, mom_cd=4,
    probe_frac=0.02, probe_bar=66, probe_min=8, probe_n=1, probe_lb=12,
    probe_tp=0.030, probe_stop=-0.030, probe_hold=28, probe_cd=1,
    probe_rank="strong",  # strong|weak|dipfast
    trail_arm=0.05, trail_gb=0.008,
    trail_arm_deep=None, trail_arm_fast=None, trail_arm_mom=None,
    trail_gb_deep=None, trail_gb_fast=None, trail_gb_mom=None,
    rescue_bars=(66, 68, 70), rescue_target=10, rescue_mult=5,
    # axes beyond e2 (defaults = off / e2 behaviour)
    order="tier",          # tier | depth | norm (trig multiples)
    bounce=0,              # require close > close[bounce bars ago] for dips
    dip_cap=None,          # skip dips deeper than this (e.g. -0.12)
    dip_cap_fast=None, dip_cap_deep=None,
    mom_first=False,       # momentum before dips
    mom_min_cash_seats=1,  # seats of cash required before momentum
    max_pos=10,            # concurrent cap (room)
    max_per_sym=None,      # cap entries per symbol per window
    tp_depth_k=0.0,        # tp += k*(|trig depth|-|trig|) per position
    stop_after=None,       # (bars, level): if held>=bars and r<level exit
    trail_arm2=None,       # second trailing: (arm, gb) tighter once armed
    be_arm=None,           # breakeven stop: peak>=arm -> stop at be_level
    be_level=0.0,
    be_arm_deep=None, be_arm_fast=None, be_arm_mid=None, be_arm_mom=None,
    be_level_deep=None, be_level_fast=None, be_level_mid=None,
    be_level_mom=None,
    seat_depth_k=0.0,      # seat *= 1+k*(depth/trig-1), capped below
    seat_cap=0.249,
    vol_max=None,          # skip dip if 8-bar stdev of 1-bar rets > vol_max
    regime_lb=None,        # skip dips if median sym ret over lb < regime_min
    regime_min=None,
    fast_confirm_lb=None,  # fast also needs ret over this lb <= confirm_trig
    confirm_trig=0.0,
    deep_confirm_lb=None, deep_confirm_trig=0.0,
    rebuy_boost=1.0,       # seat multiplier on re-entry of same symbol
    late_halt=None,        # no new dip entries after trading bar >= this
    mom_late_halt=None,
    exit_close_only=True,
    partial_tp=None,       # (level, frac): sell frac once at level (not in e2)
    pyramid=None,          # add if position r <= -x (scale-in, weight-capped)
    pyramid_add=0.249,     # add size as equity frac, capped by 25% weight room
    pyramid_n=1,           # max adds per position
    pyramid_tiers=("deep", "fast", "momentum", "probe"),
    partial_seat_min=None, # buy with leftover cash if >= this equity frac
    trig_low=False,        # dip trigger on bar low instead of close
    mom_high=False,        # momentum trigger on bar high
    exit_high_tp=False,    # take-profit checked on bar high
    exit_low_stop=False,   # stop checked on bar low
    vol_norm=0.0,          # dip trig scaled by (sym vol/median vol)**vol_norm
    green_only=False,      # dip entry only if close > open
    red_only=False,        # dip entry only if close < open
    pyramid_first=False,   # scale-in before new dip entries
    mid_lb=12, mid_trig=None, mid_tp=0.03, mid_stop=-0.045,
    mid_hold=24, mid_cd=0, seat_mid=None,
    tp_decay=0.0,          # tp reduced by this per bar held
    idle_mom_trig=None,    # if >=2 seats cash idle, momentum at this trig
    idle_mom_tp=None,
    buy_cap=None,          # reject buy fill if price > decision close*(1+cap)
    sell_cap=None,         # reject sell fill if price < decision close*(1-cap)
    buy_cap_deep=None, buy_cap_fast=None, buy_cap_mom=None,
    sell_cap_deep=None, sell_cap_fast=None, sell_cap_mom=None,
    tp_delay_strong=None,  # delay TP exit while 1-bar ret > this (max tp_delay_n)
    tp_delay_n=2,
    rotate=False,          # sell weakest held to fund blocked dip candidate
    rel_dip=None,          # extra tier: ret8 - median ret8 <= rel_dip
    rel_tp=0.03, rel_stop=-0.05, rel_hold=24,
    clv_min=None, clv_max=None,  # dip entry close-location-value band
    trend_lb=None, trend_min=None,  # skip dip if ret(trend_lb) < trend_min
    mom_confirm_lb=None,   # momentum also needs ret(lb) > 0
    protect_gain=False,    # exit if r>0 and close < open
    dip_depth_min=None,    # skip dip if o_depth sum < this ($M)
)


def run(p, start, length, warmup):
    """Window seqs start..start+length-1; first `warmup` are history only.
    History before start is invisible (cold start). Returns dict."""
    end = start + length
    cash = 10000.0
    pos = {}       # sym -> dict(qty,tier,entry,entry_seq,peak,tp,stop,hold,cd,partial_done)
    pending = []   # (fill_seq, side, sym, tier, notional, decided_seq, frac)
    cooldown_until = {}
    orders_sent = 0
    trades = 0
    entries_per_sym = {}
    peak_eq = 10000.0
    max_dd = 0.0

    def ret(sym, lb, seq):
        if seq - lb < start:
            return None
        return C[sym][seq] / C[sym][seq - lb] - 1.0

    tier_cfg = {
        "rel": (p["rel_tp"], p["rel_stop"], p["rel_hold"], 0),
        "mid": (p["mid_tp"], p["mid_stop"], p["mid_hold"], p["mid_cd"]),
        "deep": (p["deep_tp"], p["deep_stop"], p["deep_hold"], p["deep_cd"]),
        "fast": (p["fast_tp"], p["fast_stop"], p["fast_hold"], p["fast_cd"]),
        "momentum": (p["mom_tp"], p["mom_stop"], p["mom_hold"], p["mom_cd"]),
        "probe": (p["probe_tp"], p["probe_stop"], p["probe_hold"], p["probe_cd"]),
    }

    for seq in range(start, end):
        # fills at this bar open
        still = []
        for (fseq, side, sym, tier, notional, dseq, frac, dclose) in pending:
            if fseq != seq:
                still.append((fseq, side, sym, tier, notional, dseq, frac,
                              dclose))
                continue
            op = O[sym][seq]
            if side == "buy":
                impact = sum(notional / d for d in OD[sym][seq])
                price = op * (1 + SLIP) * (1 + impact)
                cap = p.get("buy_cap_" + ("mom" if tier == "momentum"
                                          else tier)) or p["buy_cap"]
                if cap is not None and tier != "probe" and \
                        price > dclose * (1 + cap):
                    continue  # rejected fill: cash intact, no position
                qty = notional / price
                cash -= notional * (1 + FEE)
                if sym in pos:  # pyramid add: blend entry
                    old = pos[sym]
                    tot = old["qty"] + qty
                    old["entry"] = (old["entry"] * old["qty"] + price * qty) / tot
                    old["qty"] = tot
                    old["peak"] = max(old["peak"], price)
                else:
                    tp, stop, hold, cd = tier_cfg[tier]
                    pos[sym] = dict(qty=qty, tier=tier, entry=price,
                                    entry_seq=seq, peak=price, tp=tp,
                                    stop=stop, hold=hold, cd=cd,
                                    partial_done=False, pyr_done=False)
                trades += 1
            else:
                if sym not in pos:
                    continue
                qty_all = pos[sym]["qty"]
                qty = qty_all * frac if frac else qty_all
                amt = qty * op
                impact = sum(amt / d for d in OD[sym][seq])
                price = op * (1 - SLIP) / (1 + impact)
                cap = p.get("sell_cap_" + ("mom" if tier == "momentum"
                                           else tier)) or p["sell_cap"]
                if cap is not None and tier != "rescue" and \
                        price < dclose * (1 - cap):
                    continue  # rejected: position stays
                cash += qty * price * (1 - FEE)
                trades += 1
                if frac and frac < 1.0:
                    pos[sym]["qty"] = qty_all - qty
                    if tier != "rescue":
                        pos[sym]["partial_done"] = True
                else:
                    cd = pos[sym]["cd"] if tier != "rescue" else 1
                    del pos[sym]
                    if tier != "rescue":
                        cooldown_until[sym] = max(
                            cooldown_until.get(sym, -1), dseq + cd)
        pending = still
        pending_sell = {x[2] for x in pending if x[1] == "sell" and not x[6]}
        pending_buy = {x[2] for x in pending if x[1] == "buy"}

        equity = cash + sum(v["qty"] * C[s][seq] for s, v in pos.items())
        peak_eq = max(peak_eq, equity)
        max_dd = max(max_dd, 1 - equity / peak_eq)

        if seq - start < warmup:
            continue
        trading_bar = seq - start - warmup
        orders = []  # (side,sym,tier,notional,frac)

        # exits
        if seq + 1 < end:
            for sym in SYMS:
                v = pos.get(sym)
                if v is None or sym in pending_sell:
                    continue
                v["peak"] = max(v["peak"], H[sym][seq])
                r = C[sym][seq] / v["entry"] - 1.0
                arm = p.get("trail_arm_" + ("mom" if v["tier"] == "momentum"
                                            else v["tier"])) or p["trail_arm"]
                gb = p.get("trail_gb_" + ("mom" if v["tier"] == "momentum"
                                          else v["tier"])) or p["trail_gb"]
                trailing = (v["peak"] / v["entry"] - 1.0 >= arm
                            and C[sym][seq] <= v["peak"] * (1 - gb))
                if p["trail_arm2"] is not None:
                    a2, g2 = p["trail_arm2"]
                    trailing = trailing or (
                        v["peak"] / v["entry"] - 1.0 >= a2
                        and C[sym][seq] <= v["peak"] * (1 - g2))
                stop = v["stop"]
                be_arm = p.get("be_arm_" + ("mom" if v["tier"] == "momentum"
                                            else v["tier"])) or p["be_arm"]
                be_lvl = p.get("be_level_" + ("mom" if v["tier"] == "momentum"
                                              else v["tier"]))
                if be_lvl is None:
                    be_lvl = p["be_level"]
                if be_arm is not None and \
                        v["peak"] / v["entry"] - 1.0 >= be_arm:
                    stop = max(stop, be_lvl)
                timed = p["stop_after"] is not None and \
                    seq - v["entry_seq"] >= p["stop_after"][0] and \
                    r < p["stop_after"][1]
                if p["partial_tp"] is not None and not v["partial_done"] \
                        and r >= p["partial_tp"][0] and r < v["tp"]:
                    orders.append(("sell", sym, v["tier"], None,
                                   p["partial_tp"][1]))
                    v["partial_done"] = True  # decided; fill confirms
                    continue
                tp_eff = v["tp"] - p["tp_decay"] * (seq - v["entry_seq"])
                tp_hit = r >= tp_eff or (p["exit_high_tp"] and
                                          H[sym][seq] / v["entry"] - 1.0 >= tp_eff)
                stop_hit = r <= stop or (p["exit_low_stop"] and
                                         L[sym][seq] / v["entry"] - 1.0 <= stop)
                if tp_hit and not stop_hit and p["tp_delay_strong"] is not None \
                        and v.get("tp_delays", 0) < p["tp_delay_n"] \
                        and seq - 1 >= start and \
                        C[sym][seq] / C[sym][seq - 1] - 1.0 > p["tp_delay_strong"]:
                    v["tp_delays"] = v.get("tp_delays", 0) + 1
                    continue
                protect = p["protect_gain"] and r > 0 and \
                    C[sym][seq] < O[sym][seq]
                if tp_hit or stop_hit or trailing or timed or protect or \
                        seq - v["entry_seq"] >= v["hold"]:
                    orders.append(("sell", sym, v["tier"], None, None))
                    pending_sell.add(sym)

        exits_this_bar = len(orders)
        seat_base = equity * p["seat"]
        cash_avail = cash - sum(x[4] * (1 + FEE) for x in pending
                                if x[1] == "buy")
        room = min(10, p["max_pos"]) - len(pos) - len(pending_buy)

        def buyable(sym):
            if sym in pos or sym in pending_sell or sym in pending_buy:
                return False
            if seq <= cooldown_until.get(sym, -1):
                return False
            if p["max_per_sym"] is not None and \
                    entries_per_sym.get(sym, 0) >= p["max_per_sym"]:
                return False
            return True

        def place(sym, tier, notional):
            nonlocal cash_avail, room
            if room <= 0 or seq + 1 >= end:
                return False
            if notional < 1.0 or notional > cash_avail:
                return False
            orders.append(("buy", sym, tier, notional, None))
            pending_buy.add(sym)
            cash_avail -= notional  # bot checks notional<=cash, fee on fill
            room -= 1
            entries_per_sym[sym] = entries_per_sym.get(sym, 0) + 1
            return True

        def seat_for(sym, tier, depth_ratio=1.0):
            s = equity * (p.get("seat_" + ("mom" if tier == "momentum"
                                           else tier)) or p["seat"])
            if p["seat_depth_k"]:
                s *= 1 + p["seat_depth_k"] * (depth_ratio - 1.0)
                s = min(s, equity * p["seat_cap"])
            if entries_per_sym.get(sym, 0) > 0:
                s = min(s * p["rebuy_boost"], equity * p["seat_cap"])
            return s

        bought = set()
        # probe
        if trading_bar == p["probe_bar"] and \
                orders_sent + exits_this_bar < p["probe_min"]:
            cand = []
            for sym in SYMS:
                r = ret(sym, p["probe_lb"], seq)
                if r is not None and buyable(sym):
                    key = -r if p["probe_rank"] == "strong" else r
                    cand.append((key, sym))
            cand.sort()
            for _, sym in cand[:p["probe_n"]]:
                if place(sym, "probe", equity * p["probe_frac"]):
                    bought.add(sym)

        def dip_candidates():
            dips = []
            med8 = None
            if p["rel_dip"] is not None:
                rs = [ret(s, 8, seq) for s in SYMS]
                rs = [x for x in rs if x is not None]
                med8 = statistics.median(rs) if rs else None
            if p["late_halt"] is not None and trading_bar >= p["late_halt"]:
                return dips
            if p["regime_lb"] is not None:
                rs = [ret(s, p["regime_lb"], seq) for s in SYMS]
                rs = [x for x in rs if x is not None]
                if rs and statistics.median(rs) < p["regime_min"]:
                    return dips
            for sym in SYMS:
                if sym in bought or not buyable(sym):
                    continue
                if p["bounce"] and seq - p["bounce"] >= start and \
                        C[sym][seq] <= C[sym][seq - p["bounce"]]:
                    continue
                if p["vol_max"] is not None and seq - 8 >= start:
                    rets = [C[sym][i] / C[sym][i - 1] - 1
                            for i in range(seq - 7, seq + 1)]
                    if statistics.pstdev(rets) > p["vol_max"]:
                        continue
                if p["clv_min"] is not None or p["clv_max"] is not None:
                    rng = H[sym][seq] - L[sym][seq]
                    clv = (C[sym][seq] - L[sym][seq]) / rng if rng > 0 else 0.5
                    if p["clv_min"] is not None and clv < p["clv_min"]:
                        continue
                    if p["clv_max"] is not None and clv > p["clv_max"]:
                        continue
                if p["trend_lb"] is not None:
                    rt = ret(sym, p["trend_lb"], seq)
                    if rt is not None and rt < p["trend_min"]:
                        continue
                if p["dip_depth_min"] is not None and \
                        sum(OD[sym][seq]) < p["dip_depth_min"] * 1e6:
                    continue
                if p["green_only"] and C[sym][seq] <= O[sym][seq]:
                    continue
                if p["red_only"] and C[sym][seq] >= O[sym][seq]:
                    continue
                trig_scale = 1.0
                if p["vol_norm"] and seq - 24 >= start:
                    def vol(s):
                        rr = [C[s][i] / C[s][i - 1] - 1
                              for i in range(seq - 23, seq + 1)]
                        return statistics.pstdev(rr)
                    med_vol = statistics.median(vol(s) for s in SYMS)
                    if med_vol > 0:
                        trig_scale = min(2.0, max(0.4,
                            (vol(sym) / med_vol) ** p["vol_norm"]))
                rd = ret(sym, p["deep_lb"], seq)
                if p["trig_low"] and rd is not None:
                    rd = L[sym][seq] / C[sym][seq - p["deep_lb"]] - 1.0
                cap_d = p["dip_cap_deep"] if p["dip_cap_deep"] is not None \
                    else p["dip_cap"]
                if rd is not None and rd <= p["deep_trig"] * trig_scale and \
                        (cap_d is None or rd >= cap_d):
                    if p["deep_confirm_lb"] is not None:
                        rc = ret(sym, p["deep_confirm_lb"], seq)
                        if rc is None or rc > p["deep_confirm_trig"]:
                            pass
                        else:
                            dips.append((0, rd, sym, "deep"))
                            continue
                    else:
                        dips.append((0, rd, sym, "deep"))
                        continue
                if p["mid_trig"] is not None:
                    rm = ret(sym, p["mid_lb"], seq)
                    if p["trig_low"] and rm is not None:
                        rm = L[sym][seq] / C[sym][seq - p["mid_lb"]] - 1.0
                    if rm is not None and rm <= p["mid_trig"] * trig_scale:
                        dips.append((1, rm, sym, "mid"))
                        continue
                rf = ret(sym, p["fast_lb"], seq)
                if p["trig_low"] and rf is not None:
                    rf = L[sym][seq] / C[sym][seq - p["fast_lb"]] - 1.0
                cap_f = p["dip_cap_fast"] if p["dip_cap_fast"] is not None \
                    else p["dip_cap"]
                if rf is not None and rf <= p["fast_trig"] * trig_scale and \
                        (cap_f is None or rf >= cap_f):
                    if p["fast_confirm_lb"] is not None:
                        rc = ret(sym, p["fast_confirm_lb"], seq)
                        if rc is None or rc > p["confirm_trig"]:
                            continue
                    dips.append((2 if p["mid_trig"] is not None else 1,
                                 rf, sym, "fast"))
                elif p["rel_dip"] is not None and med8 is not None \
                        and rf is not None and rf - med8 <= p["rel_dip"]:
                    dips.append((3, rf - med8, sym, "rel"))
            if p["order"] == "depth":
                dips.sort(key=lambda x: x[1])
            elif p["order"] == "norm":
                # legacy: mid/fast ranked by absolute depth, deep discounted
                dips.sort(key=lambda x: x[1] / (p["deep_trig"] if x[3] == "deep"
                                                else p["fast_trig"]) * -1)
            elif p["order"] == "truenorm":
                trigs = {"deep": p["deep_trig"], "mid": p["mid_trig"],
                         "fast": p["fast_trig"], "rel": p["rel_dip"]}
                dips.sort(key=lambda x: -(x[1] / trigs[x[3]]))
            else:
                dips.sort()
            return dips

        def do_dips():
            for _, r, sym, tier in dip_candidates():
                trig = {"deep": p["deep_trig"], "fast": p["fast_trig"],
                        "rel": p["rel_dip"] or p["fast_trig"],
                        "mid": p["mid_trig"] or p["fast_trig"]}[tier]
                seat = seat_for(sym, tier, r / trig)
                if cash_avail < seat:
                    if p["partial_seat_min"] is not None and \
                            cash_avail >= equity * p["partial_seat_min"]:
                        seat = cash_avail / (1 + FEE)
                    elif p["seat_depth_k"] or p["rebuy_boost"] != 1.0:
                        seat = min(seat, cash_avail)
                        if seat < equity * 0.10:
                            continue
                    else:
                        break
                if place(sym, tier, seat):
                    bought.add(sym)
                    if p["tp_depth_k"]:
                        # stash tp adjustment via pending tier marker:
                        # applied at fill through tp_adj dict
                        tp_adj[sym] = p["tp_depth_k"] * (abs(r) - abs(trig))

        def do_mom():
            if p["mom_late_halt"] is not None and \
                    trading_bar >= p["mom_late_halt"]:
                return
            seat = seat_for(SYMS[0], "momentum")
            if cash_avail < seat * p["mom_min_cash_seats"]:
                return
            trig = p["mom_trig"]
            if p["idle_mom_trig"] is not None and \
                    cash_avail >= 2 * seat_for(SYMS[0], "momentum"):
                trig = min(trig, p["idle_mom_trig"])
            movers = []
            for sym in SYMS:
                if sym in bought or not buyable(sym):
                    continue
                r = ret(sym, p["mom_lb"], seq)
                if p["mom_high"] and r is not None:
                    r = H[sym][seq] / C[sym][seq - p["mom_lb"]] - 1.0
                if p["mom_confirm_lb"] is not None:
                    rc = ret(sym, p["mom_confirm_lb"], seq)
                    if rc is None or rc <= 0:
                        continue
                if r is not None and r >= trig:
                    movers.append((-r, sym))
            movers.sort()
            for _, sym in movers:
                seat = seat_for(sym, "momentum")
                if cash_avail < seat:
                    if p["partial_seat_min"] is not None and \
                            cash_avail >= equity * p["partial_seat_min"]:
                        seat = cash_avail / (1 + FEE)
                    else:
                        break
                if place(sym, "momentum", seat):
                    bought.add(sym)

        tp_adj = {}
        if p["mom_first"]:
            do_mom(); do_dips()
        else:
            do_dips(); do_mom()

        # rotate: dip candidate blocked by locked cash -> sell weakest held
        if p["rotate"] and seq + 1 < end and pos:
            blocked = [c for c in dip_candidates() if c[2] not in bought]
            seat = equity * p["seat"]
            if blocked and cash_avail < seat:
                held = [(C[s][seq] / v["entry"] - 1.0, s)
                        for s, v in pos.items() if s not in pending_sell]
                if held:
                    held.sort()
                    _, wsym = held[0]
                    orders.append(("sell", wsym, pos[wsym]["tier"],
                                   None, None))
                    pending_sell.add(wsym)

        # scale-in: add to a losing position, capped by 25% weight room
        if p["pyramid"] is not None and seq + 1 < end:
            for sym in SYMS:
                v = pos.get(sym)
                if v is None or sym in pending_sell or sym in bought:
                    continue
                if v["tier"] not in p["pyramid_tiers"]:
                    continue
                if v.get("pyr_count", 0) >= p["pyramid_n"]:
                    continue
                r = C[sym][seq] / v["entry"] - 1.0
                if r <= -p["pyramid"]:
                    weight_room = 0.25 * equity - v["qty"] * C[sym][seq]
                    add = min(equity * p["pyramid_add"], weight_room,
                              cash_avail / (1 + FEE))
                    if add >= equity * 0.01:
                        orders.append(("buy", sym, v["tier"], add, None))
                        cash_avail -= add
                        v["pyr_count"] = v.get("pyr_count", 0) + 1
                        entries_per_sym[sym] = \
                            entries_per_sym.get(sym, 0) + 1

        # rescue
        if trading_bar in p["rescue_bars"]:
            sent = orders_sent + exits_this_bar + (len(orders) - exits_this_bar)
            need = p["rescue_target"] - sent
            tiny = 1.0 * p["rescue_mult"]
            if need > 0:
                for sym in SYMS:
                    if need <= 0:
                        break
                    if sym not in bought and buyable(sym):
                        if place(sym, "probe", tiny):
                            bought.add(sym); need -= 1
                for sym in SYMS:
                    if need <= 0:
                        break
                    v = pos.get(sym)
                    if v is None or sym in pending_sell:
                        continue
                    # $5 partial: frac of position value
                    val = v["qty"] * C[sym][seq]
                    if val <= 0:
                        continue
                    frac = min(tiny / val, 0.5)
                    if frac <= 0:
                        continue
                    orders.append(("sell", sym, "rescue", None, frac))
                    need -= 1

        if p.get("_log"):
            for side, sym, tier, notional, frac in orders[:16]:
                print(seq, "ORDER", side, sym, tier,
                      f"${notional:.0f}" if notional else frac)
        for side, sym, tier, notional, frac in orders[:16]:
            pending.append((seq + 1, side, sym, tier, notional, seq, frac,
                            C[sym][seq]))
            orders_sent += 1
            if side == "buy" and sym in tp_adj:
                # remember to adjust tp when fill lands: store on pending
                pending_tp[sym] = tp_adj[sym]
        # apply tp adjustments for fills that landed this bar
        for sym, adj in list(pending_tp.items()):
            if sym in pos and adj:
                pos[sym]["tp"] += adj
                pending_tp[sym] = 0.0

    last = end - 1
    for sym, v in list(pos.items()):
        amt = v["qty"] * C[sym][last]
        impact = sum(amt / d for d in CD[sym][last])
        price = C[sym][last] * (1 - SLIP) / (1 + impact)
        cash += v["qty"] * price * (1 - FEE)
    return dict(pnl=cash - 10000.0, trades=trades, dd=max_dd)


pending_tp = {}


def evaluate(p, label=""):
    dev = run(p, 0, 136, 0)
    roll = [run(p, s, 72, 0) for s in range(65)]
    pnls = sorted(r["pnl"] for r in roll)
    return dict(label=label, dev=dev["pnl"], trades=dev["trades"],
                dd=dev["dd"], med=statistics.median(pnls),
                mean=statistics.mean(pnls), worst=pnls[0], p25=pnls[16],
                pos=sum(1 for x in pnls if x > 0),
                min_trades=min(r["trades"] for r in roll),
                roll=[r["pnl"] for r in roll])


def show(r):
    print(f"{r['label']:58s} dev={r['dev']:+9.2f} med={r['med']:+8.2f} "
          f"mean={r['mean']:+8.2f} worst={r['worst']:+8.2f} "
          f"pos={r['pos']}/65 mintr={r['min_trades']} dd={r['dd']:.3f}")


if __name__ == "__main__":
    show(evaluate(BASE, "e2 replica"))
