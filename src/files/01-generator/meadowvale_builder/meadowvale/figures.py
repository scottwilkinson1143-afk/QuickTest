"""Computes every figure quoted in the documents directly from the loaded MySQL database,
plus storyline checks that confirm the planted events show up for the chosen seed."""
import pymysql

L12 = ("2025-10-01", "2026-09-30")


def _q(cur, sql, args=None):
    cur.execute(sql, args)
    return cur.fetchall()


def _one(cur, sql, args=None):
    r = _q(cur, sql, args)
    return r[0] if r else {}


def f(v):
    return float(v) if v is not None else 0.0


def avail_expr(alias="f"):
    return f"1 - SUM({alias}.oos_flag) / NULLIF(SUM({alias}.store_open_flag), 0)"


def compute(conn):
    cur = conn.cursor(pymysql.cursors.DictCursor)
    F = {}
    A = avail_expr()

    # ------------------------------------------------------------------ headline
    r = _one(cur, f"""SELECT SUM(sales_value) s, SUM(lost_sales_value) l, {A} a FROM fact_store_day f
                      WHERE f.date_key BETWEEN %s AND %s""", L12)
    F["sales_l12"], F["lost_l12"], F["avail_l12"] = f(r["s"]), f(r["l"]), f(r["a"])
    F["lost_pct_l12"] = F["lost_l12"] / (F["sales_l12"] + F["lost_l12"])
    F["annual_sales_m"] = F["sales_l12"] / 1e6
    rows = _q(cur, f"""SELECT s.store_format k, {A} a FROM fact_store_day f JOIN dim_store s USING(store_id)
                       WHERE f.date_key BETWEEN %s AND %s GROUP BY s.store_format""", L12)
    F["avail_format"] = {x["k"]: f(x["a"]) for x in rows}
    rows = _q(cur, """SELECT band, AVG(u) v FROM (
                        SELECT CASE WHEN w.max_temp_c >= 28 THEN 'hot' ELSE 'normal' END band, t.u FROM
                        (SELECT f.date_key, f.store_id, SUM(f.demand_units) u FROM fact_store_day f JOIN dim_product p USING(product_id)
                         WHERE p.subcategory='Milk' AND MONTH(f.date_key) IN (6,7,8) AND f.store_open_flag=1
                         GROUP BY f.date_key, f.store_id) t
                        JOIN dim_store s ON s.store_id=t.store_id
                        JOIN fact_weather_day w ON w.date_key=t.date_key AND w.region=s.region) z GROUP BY band""")
    d = {x["band"]: f(x["v"]) for x in rows}
    F["milk_hot_uplift"] = d["hot"] / d["normal"] - 1 if d.get("hot") and d.get("normal") else 0.0
    rows = _q(cur, f"""SELECT p.category k, (SUM(f.waste_cost) + MAX(dw.w)) / SUM(f.sales_value) v
                       FROM fact_store_day f JOIN dim_product p USING(product_id)
                       JOIN (SELECT p2.category, SUM(g.waste_cost) w FROM fact_dc_day g JOIN dim_product p2 USING(product_id)
                             WHERE g.date_key BETWEEN %s AND %s GROUP BY p2.category) dw ON dw.category=p.category
                       WHERE f.date_key BETWEEN %s AND %s GROUP BY p.category""", L12 + L12)
    F["waste_pct"] = {x["k"]: f(x["v"]) for x in rows}

    # ------------------------------------------------------------------ EV01 North DC outage
    r = _one(cur, f"""SELECT
          1 - SUM(CASE WHEN f.date_key >= '2025-11-17' AND f.date_key <= '2025-11-21' THEN f.oos_flag END)
            / SUM(CASE WHEN f.date_key >= '2025-11-17' AND f.date_key <= '2025-11-21' THEN f.store_open_flag END) d,
          1 - SUM(CASE WHEN f.date_key < '2025-11-17' THEN f.oos_flag END) / SUM(CASE WHEN f.date_key < '2025-11-17' THEN f.store_open_flag END) p,
          SUM(CASE WHEN f.date_key BETWEEN '2025-11-17' AND '2025-11-21' THEN f.lost_sales_value END) l1,
          SUM(CASE WHEN f.date_key >= '2025-11-17' THEN f.lost_sales_value END) l2
        FROM fact_store_day f JOIN dim_store s USING(store_id)
        WHERE s.dc_id='DC01' AND f.date_key BETWEEN '2025-10-20' AND '2025-11-24'""")
    F.update(ev01_avail_during=f(r["d"]), ev01_avail_prior=f(r["p"]), ev01_lost=f(r["l1"]), ev01_lost_recovery=f(r["l2"]))
    rows = _q(cur, f"""SELECT f.date_key d, {A} a FROM fact_store_day f JOIN dim_store s USING(store_id)
                       WHERE s.dc_id='DC01' AND f.date_key BETWEEN '2025-11-17' AND '2025-11-26' GROUP BY f.date_key ORDER BY f.date_key""")
    F["ev01_daily"] = [(x["d"], f(x["a"])) for x in rows]
    rows = _q(cur, f"""SELECT p.category k, {A} a FROM fact_store_day f JOIN dim_store s USING(store_id) JOIN dim_product p USING(product_id)
                       WHERE s.dc_id='DC01' AND f.date_key BETWEEN '2025-11-17' AND '2025-11-21' GROUP BY p.category""")
    F["ev01_cat"] = {x["k"]: f(x["a"]) for x in rows}
    r = _one(cur, f"""SELECT {A} a FROM fact_store_day f JOIN dim_store s USING(store_id)
                      WHERE s.dc_id<>'DC01' AND f.date_key BETWEEN '2025-11-17' AND '2025-11-21'""")
    F["ev01_other_avail"] = f(r["a"])
    r = _one(cur, """SELECT SUM(CASE WHEN date_key BETWEEN '2025-11-17' AND '2025-11-23' THEN waste_cost END) a,
                            SUM(CASE WHEN date_key BETWEEN '2025-10-13' AND '2025-11-09' THEN waste_cost END) / 4 b
                     FROM fact_dc_day WHERE dc_id='DC01'""")
    F["ev01_dc_waste"], F["ev01_dc_waste_normal"] = f(r["a"]), f(r["b"])
    r = _one(cur, "SELECT COUNT(*) n, SUM(line_value) v FROM fact_purchase_order_line WHERE status='Rejected - DC closed'")
    F["ev01_rejected_lines"], F["ev01_rejected_value"] = int(r["n"]), f(r["v"])

    # ------------------------------------------------------------------ EV02 Iberian disruption
    IB = "('SUP01','SUP02','SUP03','SUP04')"
    rows = _q(cur, """SELECT CASE WHEN po.promised_date BETWEEN '2026-03-09' AND '2026-03-29' THEN 'during' ELSE 'feb' END w,
                             SUM(qty_received)/SUM(qty_ordered) v, AVG(otif_flag) o
                      FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
                      WHERE s.country='Spain' AND (po.promised_date BETWEEN '2026-02-01' AND '2026-02-28'
                                                   OR po.promised_date BETWEEN '2026-03-09' AND '2026-03-29')
                      GROUP BY w""")
    d = {x["w"]: x for x in rows}
    F.update(ev02_fill_before=f(d["feb"]["v"]), ev02_fill_during=f(d["during"]["v"]),
             ev02_otif_before=f(d["feb"]["o"]), ev02_otif_during=f(d["during"]["o"]))
    rows = _q(cur, f"""SELECT s.dc_name k, {A} a, SUM(f.lost_sales_value) l
                       FROM fact_store_day f JOIN dim_store s USING(store_id) JOIN dim_product p USING(product_id)
                       WHERE p.supplier_id IN {IB} AND f.date_key BETWEEN '2026-03-09' AND '2026-04-02'
                       GROUP BY s.dc_name ORDER BY a""")
    F["ev02_dc"] = [(x["k"], f(x["a"]), f(x["l"])) for x in rows]
    rows = _q(cur, """SELECT s.supplier_name k, COUNT(*) n, SUM(status='Cancelled by supplier') c, AVG(delay_days) d,
                             AVG(CASE WHEN status NOT IN ('Cancelled by supplier','Rejected - DC closed') THEN qty_received < qty_ordered END) sh
                      FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
                      WHERE po.event_id='EV02' GROUP BY s.supplier_name ORDER BY c DESC""")
    F["ev02_sup"] = [(x["k"], int(x["n"]), int(x["c"]), f(x["d"]), f(x["sh"])) for x in rows]
    F["ev02_cancelled"] = sum(x[2] for x in F["ev02_sup"])
    n_all = sum(x[1] for x in F["ev02_sup"])
    F["ev02_short_share"] = sum(x[1] * x[4] for x in F["ev02_sup"]) / max(n_all, 1)
    F["ev02_delay_min"] = min(x[3] for x in F["ev02_sup"]); F["ev02_delay_max"] = max(x[3] for x in F["ev02_sup"])
    r = _one(cur, f"""SELECT SUM(waste_cost) w FROM fact_dc_day g JOIN dim_product p USING(product_id)
                      WHERE p.supplier_id IN {IB} AND g.date_key BETWEEN '2026-03-09' AND '2026-04-05'""")
    F["ev02_dc_waste"] = f(r["w"])
    r = _one(cur, f"SELECT COUNT(*) n FROM dim_product WHERE supplier_id IN {IB}")
    F["ev02_products"] = int(r["n"])
    rows = _q(cur, f"""SELECT s.dc_name k, YEAR(f.date_key) y, {A} a
                       FROM fact_store_day f JOIN dim_store s USING(store_id) JOIN dim_product p USING(product_id)
                       WHERE p.is_imported=1 AND MONTH(f.date_key) BETWEEN 1 AND 9
                         AND NOT (f.date_key BETWEEN '2026-03-09' AND '2026-04-05')
                       GROUP BY s.dc_name, YEAR(f.date_key)""")
    F["lean"] = {(x["k"], int(x["y"])): f(x["a"]) for x in rows}

    # ------------------------------------------------------------------ EV03 Big Pot promotion
    BP = "p.pack_type='Big Pot' AND f.date_key BETWEEN '2026-05-04' AND '2026-05-17'"
    r = _one(cur, f"""SELECT SUM(f.lost_sales_value) l, SUM(f.sales_value) s, {A} a,
                             SUM(f.forecast_units)/SUM(f.demand_units) - 1 b, SUM(f.demand_units)/SUM(f.forecast_units) r
                      FROM fact_store_day f JOIN dim_product p USING(product_id) WHERE {BP}""")
    F.update(ev03_lost=f(r["l"]), ev03_sold=f(r["s"]), ev03_avail=f(r["a"]), ev03_bias=f(r["b"]), ev03_ratio=f(r["r"]))
    rows = _q(cur, f"""SELECT sp.supplier_name k, sp.lead_time_days lt, sp.orders_per_week opw, SUM(f.lost_sales_value) l, {A} a
                       FROM fact_store_day f JOIN dim_product p USING(product_id) JOIN dim_supplier sp ON sp.supplier_id=p.supplier_id
                       WHERE {BP} GROUP BY sp.supplier_name, sp.lead_time_days, sp.orders_per_week ORDER BY l DESC""")
    F["ev03_sup"] = [(x["k"], int(x["lt"]), int(x["opw"]), f(x["l"]), f(x["a"])) for x in rows]
    rows = _q(cur, f"""SELECT s.dc_name k, SUM(f.lost_sales_value) l, {A} a
                       FROM fact_store_day f JOIN dim_store s USING(store_id) JOIN dim_product p USING(product_id)
                       WHERE {BP} GROUP BY s.dc_name ORDER BY l DESC""")
    F["ev03_dc"] = [(x["k"], f(x["l"]), f(x["a"])) for x in rows]

    # ------------------------------------------------------------------ EV04 heatwave
    rows = _q(cur, """SELECT region k, MAX(max_temp_c) t FROM fact_weather_day
                      WHERE date_key BETWEEN '2026-07-13' AND '2026-07-22' GROUP BY region""")
    F["ev04_peak"] = {x["k"]: f(x["t"]) for x in rows}
    rows = _q(cur, """SELECT p.subcategory k,
                             (SUM(CASE WHEN f.date_key >= '2026-07-13' THEN f.demand_units END) / 10)
                           / (SUM(CASE WHEN f.date_key < '2026-07-13' THEN f.demand_units END) / 14) - 1 v
                      FROM fact_store_day f JOIN dim_product p USING(product_id)
                      WHERE f.date_key BETWEEN '2026-06-29' AND '2026-07-22' GROUP BY p.subcategory ORDER BY v DESC LIMIT 6""")
    F["ev04_demand"] = [(x["k"], f(x["v"])) for x in rows]
    rows = _q(cur, """SELECT s.supplier_name k, SUM(qty_received)/SUM(qty_ordered) v FROM fact_purchase_order_line po
                      JOIN dim_supplier s USING(supplier_id)
                      WHERE promised_date BETWEEN '2026-07-13' AND '2026-07-23' AND supplier_id IN ('SUP13','SUP14','SUP15')
                      GROUP BY s.supplier_name ORDER BY v""")
    F["ev04_fill"] = [(x["k"], f(x["v"])) for x in rows]
    rows = _q(cur, f"""SELECT * FROM (SELECT p.subcategory k,
                         1 - SUM(CASE WHEN f.date_key >= '2026-07-13' THEN f.oos_flag END) / SUM(CASE WHEN f.date_key >= '2026-07-13' THEN f.store_open_flag END) d,
                         1 - SUM(CASE WHEN f.date_key < '2026-07-13' THEN f.oos_flag END) / SUM(CASE WHEN f.date_key < '2026-07-13' THEN f.store_open_flag END) b
                       FROM fact_store_day f JOIN dim_product p USING(product_id)
                       WHERE f.date_key BETWEEN '2026-06-15' AND '2026-07-22' GROUP BY p.subcategory) t ORDER BY d - b LIMIT 4""")
    F["ev04_avail"] = [(x["k"], f(x["b"]), f(x["d"])) for x in rows]
    rows = _q(cur, f"""SELECT s.region k, SUM(f.lost_sales_value) l, {A} a FROM fact_store_day f JOIN dim_store s USING(store_id)
                       WHERE f.date_key BETWEEN '2026-07-13' AND '2026-07-22' GROUP BY s.region ORDER BY l DESC""")
    F["ev04_region"] = [(x["k"], f(x["l"]), f(x["a"])) for x in rows]
    r = _one(cur, """SELECT s.store_name k, SUM(f.oos_flag) n FROM fact_store_day f JOIN dim_store s USING(store_id)
                     JOIN dim_product p USING(product_id)
                     WHERE p.product_name='Semi-Skimmed Milk 4 pints' AND f.date_key BETWEEN '2026-07-01' AND '2026-07-31'
                     GROUP BY s.store_name ORDER BY n DESC LIMIT 1""")
    F["ev04_milk_store"], F["ev04_milk_days"] = r["k"], int(r["n"])

    # ------------------------------------------------------------------ EV05 Souss Valley
    rows = _q(cur, """SELECT DATE_FORMAT(promised_date, '%Y-%m') m, AVG(otif_flag) o FROM fact_purchase_order_line
                      WHERE supplier_id='SUP04' AND promised_date BETWEEN '2026-08-01' AND '2026-09-30' AND status <> 'Open'
                      GROUP BY DATE_FORMAT(promised_date, '%Y-%m') ORDER BY m""")
    F["ev05_otif_aug"], F["ev05_otif_sep"] = f(rows[0]["o"]), f(rows[1]["o"])
    rows = _q(cur, f"""SELECT p.product_name k, {A} a, SUM(f.lost_sales_value) l FROM fact_store_day f JOIN dim_product p USING(product_id)
                       WHERE p.supplier_id='SUP04' AND f.date_key BETWEEN '2026-09-18' AND '2026-09-30' GROUP BY p.product_name ORDER BY a""")
    F["ev05_prod"] = [(x["k"], f(x["a"]), f(x["l"])) for x in rows]
    rows = _q(cur, """SELECT s.supplier_name k, COUNT(*) n FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
                      WHERE po.status='Open' AND po.promised_date <= '2026-09-30' GROUP BY s.supplier_name ORDER BY n DESC""")
    F["overdue"] = [(x["k"], int(x["n"])) for x in rows]
    F["ev05_overdue"] = dict(F["overdue"]).get("Souss Valley Growers", 0)
    rows = _q(cur, """SELECT product_name k, AVG(dc_days_cover) c FROM vw_current_stock_position WHERE supplier_id='SUP04'
                      GROUP BY product_name ORDER BY c""")
    F["ev05_dc_cover"] = [(x["k"], f(x["c"])) for x in rows]

    # ------------------------------------------------------------------ suppliers
    rows = _q(cur, """SELECT s.supplier_name k, AVG(po.otif_flag) o, s.contracted_otif_pct t
                      FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
                      WHERE po.promised_date BETWEEN %s AND %s AND po.status <> 'Open'
                      GROUP BY s.supplier_name, s.contracted_otif_pct ORDER BY o""", L12)
    F["otif_l12"] = [(x["k"], f(x["o"]), f(x["t"]) / 100) for x in rows]
    rows = _q(cur, """SELECT s.supplier_name k, AVG(po.otif_flag) o, s.contracted_otif_pct t
                      FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
                      WHERE po.promised_date BETWEEN '2026-01-01' AND '2026-09-30' AND po.status <> 'Open'
                      GROUP BY s.supplier_name, s.contracted_otif_pct ORDER BY o DESC""")
    F["otif_2026_met"] = [(x["k"], f(x["o"]), f(x["t"]) / 100) for x in rows if f(x["o"]) * 100 >= f(x["t"])]
    rows = _q(cur, """SELECT promised_month m, otif_pct o FROM vw_supplier_otif_monthly
                      WHERE supplier_id='SUP01' AND promised_month BETWEEN '2025-10' AND '2026-09' ORDER BY m""")
    F["agro_months"] = len(rows)
    F["agro_months_below"] = sum(1 for x in rows if f(x["o"]) < 95)
    F["agro_best_month"] = max(f(x["o"]) for x in rows) / 100
    r = _one(cur, """SELECT SUM(CASE WHEN promised_month='2026-03' THEN 0 ELSE LEAST(5, 0.5*GREATEST(0, 95-otif_pct))/100 * v END) c,
                            SUM(CASE WHEN promised_month='2026-03' THEN 0 WHEN otif_pct <= 85 THEN 1 ELSE 0 END) capped
                     FROM (SELECT o.promised_month, o.otif_pct, SUM(po.received_value) v FROM vw_supplier_otif_monthly o
                           JOIN fact_purchase_order_line po ON po.supplier_id=o.supplier_id
                             AND DATE_FORMAT(po.promised_date, '%Y-%m')=o.promised_month
                           WHERE o.supplier_id='SUP01' AND o.promised_month BETWEEN '2025-10' AND '2026-09'
                           GROUP BY o.promised_month, o.otif_pct) t""")
    F["agro_credits"], F["agro_credit_capped_months"] = f(r["c"]), int(r["capped"])

    # ------------------------------------------------------------------ current position and what-if
    rows = _q(cur, """SELECT product_name k, AVG(store_days_cover) c, AVG(dc_days_cover) d FROM vw_current_stock_position
                      GROUP BY product_name ORDER BY c LIMIT 4""")
    F["low_cover"] = [(x["k"], f(x["c"]), f(x["d"])) for x in rows]
    r = _one(cur, """SELECT COUNT(DISTINCT CASE WHEN store_days_cover < 3 THEN store_id END) st, COUNT(DISTINCT store_id) stores,
                            SUM(store_days_cover < 3) n_lines, COUNT(*) total,
                            SUM(GREATEST(0, 3 - store_days_cover) * avg_daily_demand_28d * unit_price) l,
                            FLOOR(MIN(store_days_cover)) + 1 first_day
                     FROM vw_current_stock_position WHERE dc_id='DC02'""")
    F.update(ev06_stores=int(r["st"]), ev06_stores_total=int(r["stores"]), ev06_lines=int(r["n_lines"]),
             ev06_lines_total=int(r["total"]), ev06_lost=f(r["l"]), ev06_first_day=int(r["first_day"]))
    r = _one(cur, """SELECT SUM(GREATEST(0, 5 - (x.store_stock_incl_inbound_units + x.dc_stock_units * x.avg_daily_demand_28d / GREATEST(n.nd, 0.01))
                                / GREATEST(x.avg_daily_demand_28d, 0.01)) * x.avg_daily_demand_28d * x.unit_price) l,
                            COUNT(DISTINCT x.product_id) n
                     FROM vw_current_stock_position x
                     JOIN (SELECT dc_id, product_id, SUM(avg_daily_demand_28d) nd FROM vw_current_stock_position
                           GROUP BY dc_id, product_id) n ON n.dc_id = x.dc_id AND n.product_id = x.product_id
                     WHERE x.supplier_id='SUP01'""")
    F["agro_whatif"], F["agro_products"] = f(r["l"]), int(r["n"])
    r = _one(cur, "SELECT MAX(date_key) d FROM fact_store_day")
    F["data_end"] = r["d"]
    cur.close()
    F["checks"] = storyline_checks(F)
    return F


def storyline_checks(F):
    """Each planted story as (description, passed). Failures mean this seed tells a weaker story."""
    ev02 = {k: a for k, a, _ in F["ev02_dc"]}
    lean_s = F["lean"].get(("South DC", 2025), 0) - F["lean"].get(("South DC", 2026), 0)
    lean_o = max(F["lean"].get((d, 2025), 0) - F["lean"].get((d, 2026), 0) for d in ("North DC", "Midlands DC"))
    reg = [k for k, _, _ in F["ev04_region"]]
    souss = [k for k, _, _ in F["ev05_prod"]]
    fmt = F["avail_format"]
    otif = [k for k, _, _ in F["otif_l12"]]
    return [
        ("North DC outage drops North availability below 50%", F["ev01_avail_during"] < 0.5),
        ("Other DCs unaffected by the North DC outage (availability above 93%)", F["ev01_other_avail"] > 0.93),
        ("Iberian disruption hits South DC hardest", ev02.get("South DC", 1) == min(ev02.values())),
        ("South DC imported availability falls after the lean policy more than other DCs", lean_s > lean_o + 0.005),
        ("Big Pot promotion availability below 60%", F["ev03_avail"] < 0.6),
        ("Big Pot forecast under demand by more than 25%", F["ev03_bias"] < -0.25),
        ("Heatwave lost sales highest in the South", reg[:1] == ["South"]),
        ("Souss Valley raspberries or blackberries below 60% availability", any(a < 0.6 for k, a, _ in F["ev05_prod"] if "berries" in k)),
        ("Express stores have the lowest availability", fmt.get("Express", 1) == min(fmt.values())),
        ("Agro Levante has the worst supplier OTIF", otif[:1] == ["Agro Levante S.L."]),
        ("Agro Levante below target every month", F["agro_months_below"] == F["agro_months"]),
        ("Midlands DC 3-day what-if puts every Midlands store at risk", F["ev06_stores"] == F["ev06_stores_total"]),
    ]
