"""Build weekly stockout-risk datasets for Qlik Predict from the simulation output.

One row per store x product x Monday snapshot. Features use only information known at the end of the
snapshot day. Target: did the store-product have any out-of-stock day in the following 7 days?
The final snapshot (2026-09-28) has no target and is the scoring set.
"""
import os, sys
import numpy as np
import pandas as pd

DATA = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "data"))
rng = np.random.default_rng(7)
A = np.load(os.path.join(DATA, "_sim_arrays.npz"))
P0 = int(A["P0"])
close, sold, lost, dc_close, dc_disp, dc_oo = A["close"], A["sold"], A["lost"], A["dc_close"], A["dc_disp"], A["dc_onorder"]
temp, ntemp, promo_plan, ranged, open_ = A["temp"], A["normal_temp"], A["promo_plan"], A["ranged"], A["open"]
T = close.shape[0]
dates = pd.date_range(pd.Timestamp("2024-10-01") - pd.Timedelta(days=P0), periods=T)

st = pd.read_csv(os.path.join(DATA, "dim_store.csv"))
pr = pd.read_csv(os.path.join(DATA, "dim_product.csv"))
su = pd.read_csv(os.path.join(DATA, "dim_supplier.csv"))
dc = pd.read_csv(os.path.join(DATA, "dim_dc.csv"))
ev = pd.read_csv(os.path.join(DATA, "dim_event.csv"), keep_default_na=False)
po = pd.read_csv(os.path.join(DATA, "fact_purchase_order_line.csv"), parse_dates=["order_date", "promised_date", "actual_delivery_date"],
                 low_memory=False)

S, Pn = ranged.shape
dc_pos = {d: i for i, d in enumerate(dc.dc_id)}
store_dc = st.dc_id.map(dc_pos).to_numpy()
regions = ["North", "Midlands", "South"]
store_reg = st.region.map({r: i for i, r in enumerate(regions)}).to_numpy()
pr = pr.merge(su[["supplier_id", "country", "lead_time_days", "supplier_name"]], on="supplier_id", how="left")
oos = ((lost > 0) | (close == 0)) & open_[:, :, None] & ranged[None]

snap_idx = [i for i in range(P0 + 27, T) if dates[i].dayofweek == 0]
rows = []
for t in snap_idx:
    w = slice(t - 27, t + 1)
    s28 = sold[w].astype(float)
    avg_s = s28.mean(0); sd_s = s28.std(0)
    oos28 = oos[w].sum(0)
    dc_avg_disp = dc_disp[w].mean(0)
    dcc = dc_close[t]; dco = dc_oo[t]
    # supplier OTIF over last 8 weeks (by promised date)
    pw = po[(po.promised_date > dates[t] - pd.Timedelta(days=56)) & (po.promised_date <= dates[t]) &
            (po.actual_delivery_date <= dates[t])]
    otif = pw.groupby("supplier_id").otif_flag.mean()
    sup_otif = pr.supplier_id.map(otif).fillna(0.95).to_numpy()
    # overdue PO lines open at t (promised <= t, not yet arrived)
    od = po[(po.promised_date <= dates[t]) & ((po.actual_delivery_date > dates[t]) | po.actual_delivery_date.isna())]
    odc = od.groupby(["dc_id", "product_id"]).size()
    overdue = np.zeros((len(dc), Pn))
    for (d_, p_), n in odc.items():
        overdue[dc_pos[d_], int(p_[1:]) - 1] = n
    # known disruptions active at t
    active = ev[(pd.to_datetime(ev.start_date) <= dates[t]) &
                ((ev.end_date == "") | (pd.to_datetime(ev.end_date.replace("", "2099-01-01")) >= dates[t]))]
    act_sup = set(s for x in active.affected_supplier_ids for s in x.split(",") if s)
    act_dc = set(active.affected_dc_id) - {""}
    fut = slice(t + 1, min(t + 8, T))
    has_target = t + 7 < T
    promo_next = promo_plan[fut].max(0) if t + 1 < T else np.ones(Pn)
    # temperature "forecast" = actual + forecast error
    if t + 1 < T:
        tf = temp[fut] + rng.normal(0, 1.2, temp[fut].shape)
        tf_max = tf.max(0); tf_anom = (tf - ntemp[fut]).mean(0)
    else:
        tf_max = temp[t]; tf_anom = temp[t] - ntemp[t]
    if t + 7 >= T:   # scoring week: use a 7-day outlook built from the last known week (no future data)
        tf_max = temp[t - 6:t + 1].max(0) + rng.normal(0, 1.2, 3)
        tf_anom = (temp[t - 6:t + 1] - ntemp[t - 6:t + 1]).mean(0)
    si, pj = np.nonzero(ranged)
    d_i = store_dc[si]
    r = pd.DataFrame({
        "snapshot_date": dates[t].date(), "store_id": st.store_id.to_numpy()[si], "product_id": pr.product_id.to_numpy()[pj],
        "store_format": st.store_format.to_numpy()[si], "region": st.region.to_numpy()[si], "dc_id": st.dc_id.to_numpy()[si],
        "category": pr.category.to_numpy()[pj], "subcategory": pr.subcategory.to_numpy()[pj],
        "supplier_id": pr.supplier_id.to_numpy()[pj], "supplier_country": pr.country.to_numpy()[pj],
        "is_imported": pr.is_imported.to_numpy()[pj], "shelf_life_days": pr.shelf_life_days.to_numpy()[pj],
        "supplier_lead_time_days": pr.lead_time_days.to_numpy()[pj],
        "store_closing_stock": close[t, si, pj],
        "avg_daily_sales_28d": avg_s[si, pj].round(2),
        "sales_volatility_cv_28d": np.where(avg_s[si, pj] > 0, sd_s[si, pj] / np.maximum(avg_s[si, pj], 0.01), 0).round(3),
        "store_days_cover": np.minimum(close[t, si, pj] / np.maximum(avg_s[si, pj], 0.1), 30).round(2),
        "oos_days_last_28d": oos28[si, pj],
        "dc_days_cover": np.minimum(dcc[d_i, pj] / np.maximum(dc_avg_disp[d_i, pj], 0.1), 60).round(2),
        "dc_on_order_days": np.minimum(dco[d_i, pj] / np.maximum(dc_avg_disp[d_i, pj], 0.1), 60).round(2),
        "dc_safety_stock_policy_days": np.where((dc.dc_id.to_numpy()[d_i] == "DC03") & (dates[t] >= pd.Timestamp("2026-01-05")), 0.5, 2.0),
        "supplier_otif_pct_8w": (100 * sup_otif[pj]).round(1),
        "overdue_po_lines": overdue[d_i, pj].astype(int),
        "promo_planned_next_7d": (promo_next[pj] > 1.01).astype(int),
        "promo_planned_uplift": promo_next[pj].round(2),
        "forecast_max_temp_next_7d_c": tf_max[store_reg[si]].round(1),
        "forecast_temp_anomaly_next_7d_c": tf_anom[store_reg[si]].round(1),
        "known_disruption_active": (np.isin(pr.supplier_id.to_numpy()[pj], list(act_sup)) |
                                    np.isin(st.dc_id.to_numpy()[si], list(act_dc))).astype(int),
    })
    if has_target:
        nxt = oos[t + 1:t + 8][:, si, pj]
        r["oos_days_next_7d"] = nxt.sum(0)
        r["stockout_next_7d"] = np.where(nxt.any(0), "Yes", "No")
    else:
        r["oos_days_next_7d"] = np.nan
        r["stockout_next_7d"] = ""
    rows.append(r)

ml = pd.concat(rows, ignore_index=True)
ml.insert(0, "row_id", np.arange(1, len(ml) + 1))
ml["oos_days_next_7d"] = pd.array(ml["oos_days_next_7d"], dtype="Float64").astype("Int64")
train = ml[ml.stockout_next_7d != ""]
score = ml[ml.stockout_next_7d == ""].drop(columns=["oos_days_next_7d", "stockout_next_7d"])
train.to_csv(os.path.join(DATA, "ml_stockout_training.csv"), index=False, lineterminator="\n")
score.to_csv(os.path.join(DATA, "ml_stockout_scoring.csv"), index=False, lineterminator="\n")
print(f"training rows {len(train):,}  positives {(train.stockout_next_7d=='Yes').mean():.1%}  scoring rows {len(score):,}")
