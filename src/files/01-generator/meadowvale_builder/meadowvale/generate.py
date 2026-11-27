"""Meadowvale Grocers - retail supply chain simulation.

Simulates daily store and DC inventory for two categories (Fresh Produce, Chilled Dairy) across
30 stores and 3 DCs, with supplier purchase orders, perishable ageing (FIFO by age), promotions,
weather-driven demand, and planted disruption events. Writes CSV files ready for MySQL.

Usage:  python generate.py [output_dir] [--seed N]
"""
import sys, os, math, argparse
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalogue as C

ap = argparse.ArgumentParser()
ap.add_argument("out", nargs="?", default=os.path.join(os.path.dirname(__file__), "..", "data"))
ap.add_argument("--seed", type=int, default=20261022)
args = ap.parse_args()
OUT = os.path.abspath(args.out)
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(args.seed)

SIM_START = pd.Timestamp("2024-09-03")   # burn-in
PUB_START = pd.Timestamp("2024-10-01")
PUB_END = pd.Timestamp("2026-09-30")
dates = pd.date_range(SIM_START, PUB_END, freq="D")
T = len(dates)
date_idx = {d: i for i, d in enumerate(dates)}
def di(s): return date_idx[pd.Timestamp(s)]

# ======================================================================== dimensions
dc_df = pd.DataFrame(C.DCS, columns=["dc_id", "dc_name", "town", "region", "latitude", "longitude",
                                     "safety_stock_days", "safety_stock_days_from_2026_01_05"])
dc_ids = list(dc_df.dc_id)
Dn = len(dc_ids)
dc_pos = {d: i for i, d in enumerate(dc_ids)}

st_df = pd.DataFrame(C.STORES, columns=["store_id", "store_name", "town", "store_format", "dc_id",
                                        "latitude", "longitude", "sales_area_sqft", "opened_year"])
st_df["region"] = st_df.dc_id.map(dict(zip(dc_df.dc_id, dc_df.region)))
S = len(st_df)
store_dc = st_df.dc_id.map(dc_pos).to_numpy()
store_region = st_df.region.to_numpy()
fmt = st_df.store_format.to_numpy()

sup_df = pd.DataFrame(C.SUPPLIERS, columns=["supplier_id", "supplier_name", "country", "origin_region",
                                            "supply_route", "lead_time_days", "order_days", "arrival_age_days",
                                            "base_on_time", "base_in_full", "contracted_otif_pct"])
sup_pos = {s: i for i, s in enumerate(sup_df.supplier_id)}
DAYNAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
sup_df["order_days_text"] = sup_df.order_days.apply(lambda t: ",".join(DAYNAMES[i] for i in t))
sup_df["orders_per_week"] = sup_df.order_days.apply(len)

prod = pd.DataFrame(C.PRODUCTS, columns=["base_name", "subcategory", "pack_size", "supplier_id", "shelf_life_days",
                                         "case_pack", "base_units", "unit_price", "pack_type"])
prod["category"] = np.where(prod.subcategory.isin(C.DAIRY_SUBCATS), "Chilled Dairy", "Fresh Produce")
prod["product_name"] = prod.base_name + " " + prod.pack_size
prod["product_id"] = [f"P{i+1:03d}" for i in range(len(prod))]
prod["sku"] = [f"MV{100000 + i*7 + 11}" for i in range(len(prod))]
prod["unit_cost"] = (prod.unit_price * rng.uniform(0.62, 0.74, len(prod))).round(2)
prod = prod.merge(sup_df[["supplier_id", "country"]], on="supplier_id")
prod["is_imported"] = (prod.country != "United Kingdom").astype(int)
prod["temperature_sensitive"] = prod.subcategory.map(lambda s: int(C.SUBCATS[s][2] >= 0.02))
prod = prod.sort_values("product_id").reset_index(drop=True)
Pn = len(prod)
life = prod.shelf_life_days.to_numpy()
case = prod.case_pack.to_numpy()
price = prod.unit_price.to_numpy()
cost = prod.unit_cost.to_numpy()
p_sup = prod.supplier_id.map(sup_pos).to_numpy()
p_lt = sup_df.lead_time_days.to_numpy()[p_sup]
p_arr_age = sup_df.arrival_age_days.to_numpy()[p_sup]
p_orders_wk = sup_df.orders_per_week.to_numpy()[p_sup]
p_review = 7.0 / p_orders_wk
p_on_time = sup_df.base_on_time.to_numpy()[p_sup]
p_in_full = sup_df.base_in_full.to_numpy()[p_sup]
order_day_mask = np.zeros((7, Pn), bool)
for j, s in enumerate(p_sup):
    for d in sup_df.order_days[s]:
        order_day_mask[d, j] = True
AMAX = int(life.max()) + 12
ages = np.arange(AMAX)

# ---------------------------------------------------------------- ranging
base = prod.base_units.to_numpy().astype(float) * 4.0   # units per Metro store per day
ranged = np.zeros((S, Pn), bool)
for s in range(S):
    share = C.FORMAT_RANGE[fmt[s]]
    if share >= 1:
        ranged[s] = True
        continue
    # keep the best sellers plus a random tail
    score = base * rng.lognormal(0, 0.6, Pn)
    k = int(round(share * Pn))
    ranged[s, np.argsort(-score)[:k]] = True
store_mult = np.array([C.FORMAT_MULT[f] for f in fmt]) * rng.lognormal(0, 0.12, S)
base_rate = base[None, :] * store_mult[:, None] * rng.lognormal(0, 0.22, (S, Pn)) * ranged

# ======================================================================== calendar drivers
doy = dates.dayofyear.to_numpy()
dow = dates.dayofweek.to_numpy()
years_from_start = ((dates - PUB_START).days / 365.25).to_numpy()
DOW_F = np.array([0.88, 0.86, 0.90, 0.97, 1.12, 1.25, 1.02])

sub = prod.subcategory.to_numpy()
amp = np.array([C.SUBCATS[s][0] for s in sub]); peak = np.array([C.SUBCATS[s][1] for s in sub])
for j, n in enumerate(prod.base_name):
    if n in C.SEASON_OVERRIDE:
        amp[j], peak[j] = C.SEASON_OVERRIDE[n]
heat_b = np.array([C.SUBCATS[s][2] for s in sub]); cold_b = np.array([C.SUBCATS[s][3] for s in sub])
trend = np.array([C.SUBCATS[s][4] for s in sub])
season = 1 + amp[None, :] * np.cos(2 * np.pi * (doy[:, None] - peak[None, :]) / 365.25)       # T x P
growth = (1 + trend[None, :]) ** years_from_start[:, None]

# holiday factor T x P plus store-format closures
hol = np.ones((T, Pn))
xmas = np.array([C.XMAS_OVERRIDE.get(n, C.XMAS.get(s, 1.25)) for n, s in zip(prod.base_name, sub)])
closed_all = np.zeros(T, bool); closed_big = np.zeros(T, bool)
for i, d in enumerate(dates):
    m, dd = d.month, d.day
    if m == 12 and 18 <= dd <= 24:
        ramp = 0.55 + 0.45 * (dd - 18) / 6  # build to peak on 23/24
        hol[i] = 1 + (xmas - 1) * ramp
    elif m == 12 and dd == 25:
        closed_all[i] = True
    elif m == 12 and dd == 26:
        hol[i] = 0.55
    elif m == 12 and dd == 31:
        hol[i] = 1.10
    elif m == 1 and dd == 1:
        hol[i] = 0.60
    ds = d.strftime("%Y-%m-%d")
    if ds in C.EASTER_SUNDAYS:
        closed_big[i] = True
        hol[i] = 0.9
    if ds in C.BANK_HOLIDAYS and C.BANK_HOLIDAYS[ds] not in ("Christmas Day", "Boxing Day", "New Year's Day"):
        hol[i] *= 0.92
    # BBQ effect: the weekend before May / August bank holidays
    for bh in ("2025-05-26", "2025-08-25", "2026-05-25", "2026-08-31", "2025-05-05", "2026-05-04"):
        delta = (pd.Timestamp(bh) - d).days
        if 1 <= delta <= 3:
            hol[i] *= np.where(np.isin(sub, ["Salad & Leaves", "Tomatoes & Salad Veg", "Berries", "Cheese"]), 1.18, 1.0)

store_open = np.ones((T, S), bool)
store_open[closed_all] = False
big = np.isin(fmt, ["Large", "Metro"])
store_open[np.ix_(closed_big, big)] = False

# ---------------------------------------------------------------- weather: daily max temp by region
regions = ["North", "Midlands", "South"]
reg_off = {"North": -1.3, "Midlands": 0.0, "South": 1.1}
reg_amp = {"North": 7.2, "Midlands": 7.8, "South": 8.0}
common = np.zeros(T); local = np.zeros((T, 3))
for i in range(1, T):
    common[i] = 0.75 * common[i - 1] + rng.normal(0, 2.2)
    local[i] = 0.6 * local[i - 1] + rng.normal(0, 0.9, 3)
normal_temp = np.zeros((T, 3)); temp = np.zeros((T, 3))
for r, reg in enumerate(regions):
    normal_temp[:, r] = 14.2 + reg_off[reg] + reg_amp[reg] * np.cos(2 * np.pi * (doy - 202) / 365.25)
    temp[:, r] = normal_temp[:, r] + common + local[:, r]
def bump(start, end, peaks):
    a, b = di(start), di(end)
    n = b - a + 1
    shape = np.sin(np.linspace(0.25, np.pi - 0.25, n)) ** 0.7
    for r, reg in enumerate(regions):
        temp[a:b + 1, r] = normal_temp[a:b + 1, r] + peaks[reg] * shape + 0.3 * local[a:b + 1, r]
bump("2026-07-13", "2026-07-22", {"North": 8.5, "Midlands": 10.5, "South": 11.5})   # EV04 heatwave
bump("2025-06-19", "2025-06-24", {"North": 5.0, "Midlands": 6.0, "South": 6.5})     # minor warm spell (not an event)
temp = temp.round(1); normal_temp = normal_temp.round(1)
reg_pos = {r: i for i, r in enumerate(regions)}
store_reg_i = np.array([reg_pos[r] for r in store_region])

def temp_effect(tmax):  # tmax: S array -> S x P multiplier
    hot = np.clip(tmax[:, None] - 21, 0, None)
    cold = np.clip(6 - tmax[:, None], 0, None)
    e = 1 + heat_b[None, :] * hot + cold_b[None, :] * cold
    return np.clip(e, 0.6, 2.2)

# ---------------------------------------------------------------- promotions
big_pot = (prod.pack_type == "Big Pot").to_numpy()
EV03_A, EV03_B = di("2026-05-04"), di("2026-05-17")
promo_rows = []
promo_actual = np.ones((T, Pn)); promo_plan = np.ones((T, Pn)); promo_disc = np.zeros((T, Pn))
promo_id_arr = np.full((T, Pn), "", dtype=object)
mondays = [i for i in range(T) if dow[i] == 0 and dates[i] >= PUB_START - pd.Timedelta(days=14)]
pid = 0
for j in range(Pn):
    i = int(rng.integers(0, 6)) * 7
    nxt = mondays[0] + i
    while nxt < T:
        dur = 14 if rng.random() < 0.6 else 7
        a, b = nxt, min(nxt + dur - 1, T - 1)
        skip = (big_pot[j] and not (b < EV03_A - 7 or a > EV03_B + 7)) or (dates[a].month == 12 and dates[a].day > 10)
        if not skip:
            disc = float(rng.choice([0.20, 0.25, 0.25, 0.33]))
            uplift = 1 + disc * rng.uniform(2.0, 3.2)
            planned = uplift * rng.normal(1.0, 0.10)
            pid += 1
            promo_key = f"PR{pid:04d}"
            mech = {0.20: "20% off", 0.25: "25% off", 0.33: "Save a third"}[disc]
            promo_rows.append(dict(promo_id=promo_key, product_id=prod.product_id[j], promo_name=f"{mech} {prod.product_name[j]}",
                                   mechanic=mech, start_date=dates[a].date(), end_date=dates[b].date(),
                                   discount_pct=round(disc * 100, 1), planned_uplift=round(planned, 2),
                                   uplift_in_forecast=1, is_national=1))
            promo_actual[a:b + 1, j] = uplift; promo_plan[a:b + 1, j] = planned
            promo_disc[a:b + 1, j] = disc; promo_id_arr[a:b + 1, j] = promo_key
        nxt += int(rng.integers(6, 11)) * 7
# EV03: the Big Pot trap - real uplift 2.4, forecast left at 1.0
for j in np.where(big_pot)[0]:
    pid += 1
    promo_key = f"PR{pid:04d}"
    promo_rows.append(dict(promo_id=promo_key, product_id=prod.product_id[j], promo_name=f"Big Pot Fortnight 2 for 4 GBP {prod.product_name[j]}",
                           mechanic="2 for 4 GBP", start_date=dates[EV03_A].date(), end_date=dates[EV03_B].date(),
                           discount_pct=30.0, planned_uplift=1.0, uplift_in_forecast=0, is_national=1))
    promo_actual[EV03_A:EV03_B + 1, j] = rng.uniform(2.2, 2.6)
    promo_plan[EV03_A:EV03_B + 1, j] = 1.0
    promo_disc[EV03_A:EV03_B + 1, j] = 0.30
    promo_id_arr[EV03_A:EV03_B + 1, j] = promo_key
promo_df = pd.DataFrame(promo_rows)
promo_df = promo_df[pd.to_datetime(promo_df.end_date) >= PUB_START]

# ======================================================================== simulation state
store_stock = np.zeros((S, Pn, AMAX), np.int32)
dc_stock = np.zeros((Dn, Pn, AMAX), np.int32)
in_transit = np.zeros((S, Pn), np.int32); in_transit_age = np.ones((S, Pn), np.int32)
adj = np.ones((S, Pn))
on_order = np.zeros((Dn, Pn), np.int64)
ema_order = np.zeros((Dn, Pn))
pending = {}   # arrival day -> list of (dc, p, qty_received, qty_ordered, arrival_age)

# record arrays (T x S x P)
R = {k: np.zeros((T, S, Pn), np.int32) for k in
     ["demand", "sold", "lost", "open", "deliv", "order", "inbound", "waste", "close"]}
R_fc = np.zeros((T, S, Pn), np.float32)
RD = {k: np.zeros((T, Dn, Pn), np.int32) for k in ["open", "recv", "disp", "waste", "close", "req", "onorder"]}
po_chunks = []
po_seq = 0

EV01_A, EV01_B = di("2025-11-17"), di("2025-11-21")
EV02_A, EV02_B = di("2026-03-09"), di("2026-03-29")
EV04_A, EV04_B = di("2026-07-13"), di("2026-07-22")
EV05_A = di("2026-09-18")
LEAN_I = di(C.LEAN_POLICY_START)
iberian = np.isin(prod.supplier_id, C.IBERIAN_SUPPLIERS)
heat_cap = np.isin(prod.supplier_id, C.HEATWAVE_CAPPED_SUPPLIERS)
souss = (prod.supplier_id == "SUP04").to_numpy()
north = dc_pos["DC01"]
safety_fmt = np.array([C.FORMAT_SAFETY[f] for f in fmt])
min_disp = np.where(fmt == "Express", 2, 4)

def plan_at(i):
    """Plan forecast (S x P) for day i: everything the planner knows, at normal temperature."""
    tn = normal_temp[i, store_reg_i]
    f = base_rate * DOW_F[dow[i]] * season[i] * growth[i] * hol[i] * promo_plan[i] * temp_effect(tn)
    return f * store_open[i][:, None]

def fifo_remove(stock, qty):
    """Remove qty (shape stock[...,0]) from oldest ages first. Returns removed-by-age."""
    rev = stock[..., ::-1]
    cs = np.cumsum(rev, axis=-1)
    take = np.clip(qty[..., None] - (cs - rev), 0, rev)
    stock -= take[..., ::-1]
    return take[..., ::-1]

# initial stock
f0 = plan_at(0)
store_stock[:, :, 1] = np.ceil(f0 * 2).astype(np.int32)
for d in range(Dn):
    st = store_dc == d
    dcf = f0[st].sum(0)
    dc_stock[d, :, :] = 0
    dc_stock[d, np.arange(Pn), np.minimum(p_arr_age, AMAX - 1)] = np.ceil(dcf * (p_lt + p_review + 2)).astype(np.int32)

store_life_mask = ages[None, :] >= life[:, None]            # P x A  (expired at store)
dc_life_mask = ages[None, :] >= np.maximum(life - 2, 1)[:, None]   # P x A  (cannot dispatch, written off)

# ======================================================================== daily loop
for i in range(T):
    d = dates[i]
    # ---- 1. age stock by one day, store receives yesterday's dispatch
    store_stock[..., 1:] = store_stock[..., :-1].copy(); store_stock[..., 0] = 0
    dc_stock[..., 1:] = dc_stock[..., :-1].copy(); dc_stock[..., 0] = 0
    open_ = store_stock.sum(-1)
    if in_transit.any():
        si, pj = np.nonzero(in_transit)
        np.add.at(store_stock, (si, pj, np.minimum(in_transit_age[si, pj], AMAX - 1)), in_transit[si, pj])
    R["deliv"][i] = in_transit
    in_transit[:] = 0
    R["open"][i] = open_
    # ---- 2. DC receives supplier deliveries due today
    RD["open"][i] = dc_stock.sum(-1)
    recv = np.zeros((Dn, Pn), np.int64)
    for (dd, pj, q, qo, age) in pending.pop(i, []):
        on_order[dd, pj] -= qo
        if q > 0:
            dc_stock[dd, pj, min(age, AMAX - 1)] += q
            recv[dd, pj] += q
    RD["recv"][i] = recv
    # ---- 3. customer demand and sales
    tmax = temp[i, store_reg_i]
    mu = base_rate * DOW_F[dow[i]] * season[i] * growth[i] * hol[i] * promo_actual[i] * temp_effect(tmax)
    mu *= store_open[i][:, None]
    lam = mu * rng.gamma(9.0, 1 / 9.0, mu.shape)
    demand = rng.poisson(lam).astype(np.int32)
    avail = store_stock.sum(-1)
    sold = np.minimum(demand, avail)
    fifo_remove(store_stock, sold)
    R["demand"][i] = demand; R["sold"][i] = sold; R["lost"][i] = demand - sold
    # ---- 4. store waste: expired stock plus small damage shrink on produce
    exp_w = (store_stock * store_life_mask[None]).sum(-1)
    store_stock *= ~store_life_mask[None]
    produce = (prod.category == "Fresh Produce").to_numpy()
    onh = store_stock.sum(-1)
    dmg = rng.binomial(onh, np.where(produce, 0.013, 0.003)[None, :])
    fifo_remove(store_stock, dmg)
    R["waste"][i] = exp_w + dmg
    R["close"][i] = store_stock.sum(-1)
    # ---- 5. adaptive forecast (learns from SALES, i.e. censored demand)
    plan_today = plan_at(i)
    ok = (plan_today > 0.3) & store_open[i][:, None]
    ratio = np.where(ok, sold / np.maximum(plan_today, 1e-6), 1.0)
    adj = np.where(ok, np.clip(adj * 0.88 + 0.12 * np.clip(ratio, 0.3, 3.0), 0.7, 1.7), adj)
    R_fc[i] = plan_today * adj
    # ---- 6. store orders to DC (for delivery tomorrow)
    if True:   # last day too (uses same-day plan as the outlook) so inbound stock is visible at period end
        f1 = plan_at(min(i + 1, T - 1)) * adj
        f2 = plan_at(min(i + 2, T - 1)) * adj
        target = f1 + safety_fmt[:, None] * f2
        target = np.where(ranged, np.maximum(target, min_disp[:, None] * (f1 > 0)), 0)
        need = np.maximum(0, target - store_stock.sum(-1))
        order = (np.ceil(need / case[None, :]) * case[None, :]).astype(np.int64)
        order *= ranged
        R["order"][i] = order
    # ---- 7. DC dispatch (allocation), DC write-offs
    dc_w = (dc_stock * dc_life_mask[None]).sum(-1)
    dc_stock *= ~dc_life_mask[None]
    cap = 1.0
    if EV01_A <= i <= EV01_B: cap_n = 0.0
    elif i == EV01_B + 1: cap_n = 0.5
    elif i == EV01_B + 2: cap_n = 0.8
    else: cap_n = 1.0
    disp_tot = np.zeros((Dn, Pn), np.int64)
    for dd in range(Dn):
        st = np.where(store_dc == dd)[0]
        req = order[st].sum(0)
        RD["req"][i, dd] = req
        capf = cap_n if dd == north else cap
        avail_dc = np.floor(dc_stock[dd].sum(-1) * capf).astype(np.int64)
        share = np.where(req > 0, np.minimum(1.0, avail_dc / np.maximum(req, 1)), 0)
        alloc = np.floor(order[st] * share[None, :]).astype(np.int64)
        tot = alloc.sum(0)
        taken = fifo_remove(dc_stock[dd], tot)       # P x A
        avg_age = np.where(tot > 0, (taken * ages[None, :]).sum(-1) / np.maximum(tot, 1), 1)
        in_transit[st] = alloc
        in_transit_age[st] = np.round(avg_age + 1).astype(np.int32)[None, :].repeat(len(st), 0)
        disp_tot[dd] = tot
    RD["disp"][i] = disp_tot
    R["inbound"][i] = in_transit
    RD["waste"][i] = dc_w
    RD["close"][i] = dc_stock.sum(-1)
    # ---- 8. DC purchase orders to suppliers
    wd = dow[i]
    ordering = order_day_mask[wd]
    if ordering.any() and i + 1 < T:
        horizon_plan = np.zeros((Dn, Pn))
        look = int(p_lt.max() + 5)
        fs = np.stack([plan_at(min(i + k, T - 1)) * adj for k in range(1, look + 1)])   # look x S x P
        daily_dc = np.stack([fs[:, store_dc == dd].sum(1) for dd in range(Dn)], 1)     # look x D x P
        for dd in range(Dn):
            ss = dc_df.safety_stock_days[dd] if i < LEAN_I else dc_df.safety_stock_days_from_2026_01_05[dd]
            ss_eff = np.clip(np.minimum(ss, life - p_arr_age - p_review - 2.5), 0.3, None)
            cover = p_lt + p_review + ss_eff
            # sum forecast over cover days (fractional last day)
            cum = np.cumsum(daily_dc[:, dd], axis=0)
            k = np.floor(cover).astype(int)
            frac = cover - k
            tgt = cum[np.clip(k - 1, 0, look - 1), np.arange(Pn)] + frac * daily_dc[np.clip(k, 0, look - 1), dd, np.arange(Pn)]
            ip = dc_stock[dd].sum(-1) + on_order[dd]
            q = np.maximum(0, tgt - ip)
            q = (np.ceil(q / case) * case).astype(np.int64)
            q = np.where(ordering, q, 0)
            js = np.nonzero(q)[0]
            if len(js) == 0:
                continue
            # header per supplier
            for s_i in np.unique(p_sup[js]):
                lines = js[p_sup[js] == s_i]
                sid = sup_df.supplier_id[s_i]
                lt = int(sup_df.lead_time_days[s_i])
                promised = i + lt
                on_t, in_f = sup_df.base_on_time[s_i], sup_df.base_in_full[s_i]
                if sid == "SUP04" and promised >= EV05_A:
                    on_t, in_f = 0.40, 0.55
                delay = 0 if rng.random() < on_t else int(rng.choice([1, 1, 1, 2, 2, 3]))
                if sid == "SUP04" and promised >= EV05_A and delay:
                    delay = int(rng.integers(2, 5))
                cancelled = False; event = ""
                if sid in C.IBERIAN_SUPPLIERS and EV02_A <= promised <= EV02_B:
                    delay += int(rng.choice([0, 1, 2, 2, 3, 3, 4])); event = "EV02"
                    cancelled = rng.random() < 0.08
                if sid == "SUP04" and promised >= EV05_A:
                    event = "EV05"
                actual = promised + delay
                rejected = (dd == north) and (EV01_A <= actual <= EV01_B)
                if rejected: event = "EV01"
                po_seq += 1
                po_no = f"PO{po_seq:07d}"
                qo = q[lines]
                fill = np.ones(len(lines))
                short = rng.random(len(lines)) > in_f
                fill[short] = rng.uniform(0.45 if sid == "SUP04" and promised >= EV05_A else 0.55, 0.95, short.sum())
                if event == "EV02":
                    hit = rng.random(len(lines)) < 0.7
                    fill = np.where(hit, fill * rng.uniform(0.62, 0.92, len(lines)), fill)
                if EV04_A <= promised <= EV04_B + 1 and sid in C.HEATWAVE_CAPPED_SUPPLIERS:
                    capq = 1.10 * np.maximum(ema_order[dd, lines], 1)
                    fill = np.minimum(fill, capq / qo)
                    event = "EV04"
                if EV03_A - 3 <= promised <= EV03_B and big_pot[lines].any() and not event:
                    event = ""
                qr = np.floor(qo * fill).astype(np.int64)
                short_l = qr < qo
                status = np.where(short_l, "Delivered short", "Delivered").astype(object)
                if delay > 0:
                    status = np.where(short_l, "Delivered late, short", "Delivered late").astype(object)
                if cancelled:
                    qr[:] = 0; status[:] = "Cancelled by supplier"
                elif rejected:
                    qr[:] = 0; status[:] = "Rejected - DC closed"
                arr_age = int(sup_df.arrival_age_days[s_i]) + delay
                on_order[dd, lines] += qo
                if not (EV04_A <= promised <= EV04_B + 1):
                    ema_order[dd, lines] = np.where(ema_order[dd, lines] == 0, qo, 0.85 * ema_order[dd, lines] + 0.15 * qo)
                if actual < T:
                    pending.setdefault(actual, []).extend(
                        (dd, int(pj), int(r), int(o), arr_age) for pj, r, o in zip(lines, qr, qo))
                    stat = status
                    act_date = actual
                else:
                    stat = np.full(len(lines), "Open", dtype=object)
                    act_date = -1
                    pending.setdefault(actual, [])
                po_chunks.append(pd.DataFrame(dict(
                    po_number=po_no, po_line=np.arange(1, len(lines) + 1), supplier_idx=s_i, dc_idx=dd,
                    product_idx=lines, order_i=i, promised_i=promised, actual_i=act_date,
                    qty_ordered=qo, qty_received=np.where(stat == "Open", 0, qr), status=stat, event_id=event)))
    RD["onorder"][i] = on_order
    if i % 60 == 0:
        print(f"  simulated {d.date()}", flush=True)

print("simulation done; writing files")

# ======================================================================== outputs
P0 = date_idx[PUB_START]
pub = slice(P0, T)
pdates = dates[P0:]

def save(df, name):
    df.to_csv(os.path.join(OUT, name + ".csv"), index=False, lineterminator="\n")
    print(f"  {name}: {len(df):,} rows")

# ---- dim_date
event_by_day = {}
for e in C.EVENTS:
    a = pd.Timestamp(e["start"]); b = pd.Timestamp(e["end"]) if e["end"] else PUB_END
    for x in pd.date_range(a, b):
        event_by_day[x] = e["event_id"]
dd_df = pd.DataFrame({"date_key": pdates.date})
dd_df["year"] = pdates.year; dd_df["quarter"] = "Q" + pdates.quarter.astype(str)
dd_df["year_quarter"] = pdates.year.astype(str) + "-Q" + pdates.quarter.astype(str)
dd_df["month_num"] = pdates.month; dd_df["month_name"] = pdates.strftime("%B")
dd_df["calendar_month"] = pdates.strftime("%Y-%m")
dd_df["week_start_date"] = (pdates - pd.to_timedelta(pdates.dayofweek, unit="D")).date
dd_df["iso_week"] = pdates.isocalendar().week.to_numpy()
dd_df["day_of_week_num"] = pdates.dayofweek + 1
dd_df["day_name"] = pdates.strftime("%A")
dd_df["is_weekend"] = (pdates.dayofweek >= 5).astype(int)
ds = pdates.strftime("%Y-%m-%d")
dd_df["is_bank_holiday"] = [int(x in C.BANK_HOLIDAYS) for x in ds]
dd_df["holiday_name"] = [C.BANK_HOLIDAYS.get(x, "Easter Sunday" if x in C.EASTER_SUNDAYS else "") for x in ds]
dd_df["season"] = pd.Series(pdates.month).map({12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
                                                6: "Summer", 7: "Summer", 8: "Summer", 9: "Autumn", 10: "Autumn", 11: "Autumn"}).to_numpy()
dd_df["is_christmas_peak"] = [int(d.month == 12 and 18 <= d.day <= 24) for d in pdates]
dd_df["event_id"] = [event_by_day.get(d, "") for d in pdates]
dd_df["financial_year"] = ["FY" + str(d.year + 1 if d.month >= 3 else d.year)[2:] for d in pdates]
save(dd_df, "dim_date")

save(dc_df.assign(lean_policy_note=np.where(dc_df.dc_id == "DC03", C.LEAN_POLICY_NOTE + " from " + C.LEAN_POLICY_START, "")),
     "dim_dc")
st_out = st_df.copy()
st_out["dc_name"] = st_out.dc_id.map(dict(zip(dc_df.dc_id, dc_df.dc_name)))
st_out["store_cover_policy_days"] = (1 + st_out.store_format.map(C.FORMAT_SAFETY)).round(2)
st_out["ranged_products"] = ranged.sum(1)
save(st_out[["store_id", "store_name", "town", "region", "store_format", "dc_id", "dc_name", "latitude", "longitude",
             "sales_area_sqft", "opened_year", "store_cover_policy_days", "ranged_products"]], "dim_store")

sup_out = sup_df.drop(columns=["order_days"]).rename(columns={"order_days_text": "order_days"})
sup_out["is_imported"] = (sup_out.country != "United Kingdom").astype(int)
save(sup_out[["supplier_id", "supplier_name", "country", "origin_region", "supply_route", "lead_time_days", "order_days",
              "orders_per_week", "arrival_age_days", "contracted_otif_pct", "is_imported"]], "dim_supplier")

prod_out = prod.copy()
prod_out["pack_type"] = prod_out.pack_type.replace("", "Standard")
save(prod_out[["product_id", "sku", "product_name", "base_name", "category", "subcategory", "pack_size", "pack_type",
               "supplier_id", "shelf_life_days", "case_pack", "unit_price", "unit_cost", "is_imported",
               "temperature_sensitive"]].rename(columns={"base_name": "product_line"}), "dim_product")
save(promo_df, "dim_promotion")

ev = pd.DataFrame(C.EVENTS).rename(columns={"name": "event_name", "type": "event_type", "start": "start_date",
                                             "end": "end_date", "dc": "affected_dc_id", "region": "affected_region",
                                             "category": "affected_category", "suppliers": "affected_supplier_ids",
                                             "summary": "description"})
ev["duration_days"] = [((pd.Timestamp(b) if b else PUB_END) - pd.Timestamp(a)).days + 1 for a, b in zip(ev.start_date, ev.end_date)]
save(ev[["event_id", "event_name", "event_type", "start_date", "end_date", "duration_days", "status", "severity",
         "affected_dc_id", "affected_region", "affected_category", "affected_supplier_ids", "description"]], "dim_event")
br = [(e["event_id"], s) for e in C.EVENTS for s in e["suppliers"].split(",") if s]
save(pd.DataFrame(br, columns=["event_id", "supplier_id"]), "bridge_event_supplier")

# ---- weather
w = []
for r, reg in enumerate(regions):
    w.append(pd.DataFrame({"date_key": pdates.date, "region": reg, "max_temp_c": temp[pub, r],
                           "normal_max_temp_c": normal_temp[pub, r]}))
w = pd.concat(w)
w["temp_anomaly_c"] = (w.max_temp_c - w.normal_max_temp_c).round(1)
w["is_heatwave"] = (w.max_temp_c >= 28).astype(int)
save(w, "fact_weather_day")

# ---- fact_store_day (ranged only)
si, pj = np.nonzero(ranged)
Tn = T - P0
tt = np.repeat(np.arange(P0, T), len(si))
ss_ = np.tile(si, Tn); pp_ = np.tile(pj, Tn)
g = lambda k: R[k][tt, ss_, pp_]
disc = promo_disc[tt, pp_]
sell_price = np.round(price[pp_] * (1 - disc), 2)
fs = pd.DataFrame({
    "date_key": dates[tt].date, "store_id": st_df.store_id.to_numpy()[ss_], "product_id": prod.product_id.to_numpy()[pp_],
    "store_open_flag": store_open[tt, ss_].astype(np.int8),
    "forecast_units": np.round(R_fc[tt, ss_, pp_], 1),
    "demand_units": g("demand"), "units_sold": g("sold"), "lost_units": g("lost"),
    "selling_price": sell_price,
    "sales_value": np.round(g("sold") * sell_price, 2),
    "lost_sales_value": np.round(g("lost") * sell_price, 2),
    "opening_stock": g("open"), "delivered_units": g("deliv"), "ordered_units": g("order"), "inbound_units": g("inbound"),
    "waste_units": g("waste"), "waste_cost": np.round(g("waste") * cost[pp_], 2),
    "closing_stock": g("close"),
    "promo_id": promo_id_arr[tt, pp_],
})
fs["on_promo_flag"] = (fs.promo_id != "").astype(np.int8)
fs["oos_flag"] = (((fs.lost_units > 0) | (fs.closing_stock == 0)) & (fs.store_open_flag == 1)).astype(np.int8)
save(fs, "fact_store_day")

# ---- fact_dc_day
di_, pj2 = np.meshgrid(np.arange(Dn), np.arange(Pn), indexing="ij")
di_ = di_.ravel(); pj2 = pj2.ravel()
tt2 = np.repeat(np.arange(P0, T), len(di_)); dd2 = np.tile(di_, Tn); pp2 = np.tile(pj2, Tn)
gd = lambda k: RD[k][tt2, dd2, pp2]
fd = pd.DataFrame({
    "date_key": dates[tt2].date, "dc_id": dc_df.dc_id.to_numpy()[dd2], "product_id": prod.product_id.to_numpy()[pp2],
    "opening_stock": gd("open"), "received_units": gd("recv"), "store_order_units": gd("req"),
    "dispatched_units": gd("disp"), "waste_units": gd("waste"), "closing_stock": gd("close"), "on_order_units": gd("onorder"),
})
fd["waste_cost"] = np.round(fd.waste_units * cost[pp2], 2)
fd["store_fill_rate_pct"] = np.where(fd.store_order_units > 0, np.round(100 * fd.dispatched_units / fd.store_order_units.clip(lower=1), 1), np.nan)
fd["dc_operational_flag"] = 1
mask = (fd.dc_id == "DC01") & (pd.to_datetime(fd.date_key).between("2025-11-17", "2025-11-21"))
fd.loc[mask, "dc_operational_flag"] = 0
save(fd, "fact_dc_day")

# ---- purchase orders
po = pd.concat(po_chunks, ignore_index=True)
po = po[po.order_i >= P0 - 10].copy()
po["order_date"] = dates[po.order_i.to_numpy()].date
po["promised_date"] = [dates[x].date() if x < T else (dates[-1] + pd.Timedelta(days=int(x - T + 1))).date() for x in po.promised_i]
po["actual_delivery_date"] = [dates[x].date() if x >= 0 else None for x in po.actual_i]
po = po[pd.to_datetime(po.promised_date) >= PUB_START]
po["supplier_id"] = sup_df.supplier_id.to_numpy()[po.supplier_idx]
po["dc_id"] = dc_df.dc_id.to_numpy()[po.dc_idx]
po["product_id"] = prod.product_id.to_numpy()[po.product_idx]
po["delay_days"] = np.where(po.actual_i >= 0, po.actual_i - po.promised_i, np.nan)
closed = po.status.isin(["Cancelled by supplier", "Rejected - DC closed"])
po["on_time_flag"] = np.where(po.status == "Open", np.nan, ((po.delay_days <= 0) & ~closed).astype(float))
po["in_full_flag"] = np.where(po.status == "Open", np.nan, ((po.qty_received >= po.qty_ordered) & ~closed).astype(float))
po["otif_flag"] = np.where(po.status == "Open", np.nan, po.on_time_flag * po.in_full_flag)
po["line_value"] = np.round(po.qty_ordered * cost[po.product_idx], 2)
po["received_value"] = np.round(po.qty_received * cost[po.product_idx], 2)
for c in ["delay_days", "on_time_flag", "in_full_flag", "otif_flag"]:
    po[c] = pd.array(po[c], dtype="Float64").round().astype("Int64")
po = po[["po_number", "po_line", "supplier_id", "dc_id", "product_id", "order_date", "promised_date", "actual_delivery_date",
         "qty_ordered", "qty_received", "delay_days", "on_time_flag", "in_full_flag", "otif_flag", "status", "line_value",
         "received_value", "event_id"]]
save(po, "fact_purchase_order_line")

np.savez_compressed(os.path.join(OUT, "_sim_arrays.npz"),
                    close=R["close"], sold=R["sold"], demand=R["demand"], lost=R["lost"], fc=R_fc,
                    dc_close=RD["close"], dc_disp=RD["disp"], dc_onorder=RD["onorder"], temp=temp, normal_temp=normal_temp,
                    promo_plan=promo_plan, ranged=ranged, P0=P0, open=store_open)
print("done")
