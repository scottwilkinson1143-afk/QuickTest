#!/usr/bin/env python3
"""Create (or replace) the unified fact view vw_fact_supply_chain in your MySQL database.

The view stacks store, DC and purchase-order rows into one fact table with shared keys
(date_key, store_id, dc_id, product_id), exactly as the Qlik load script concatenates them,
so a Qlik data product can relate all three to the same dimensions without loops.
Compatible with MySQL 5.7.7+ and 8.0. Creating the view moves no data and takes seconds.

    python create_unified_view.py                 # uses .env in this folder
    python create_unified_view.py --env my.env
    python create_unified_view.py --skip-check    # don't run the reconciliation counts

Settings (same as build_all.py): MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD,
MYSQL_DATABASE (default meadowvale_supply_chain), MYSQL_SSL (auto | require | verify | disable),
MYSQL_SSL_CA. Needs:  pip install PyMySQL cryptography
"""
import argparse, os, ssl, sys, time

try:
    import pymysql
except ImportError:
    sys.exit("PyMySQL is required:  pip install PyMySQL cryptography")

HERE = os.path.dirname(os.path.abspath(__file__))

VIEW_SQL = """
CREATE OR REPLACE VIEW vw_fact_supply_chain AS
SELECT
  _utf8mb4'Store' COLLATE utf8mb4_unicode_ci AS fact_source,
  f.date_key,
  f.store_id,
  s.dc_id,
  f.product_id,
  f.promo_id,
  f.store_open_flag,
  f.forecast_units,
  f.demand_units,
  f.units_sold,
  f.lost_units,
  f.selling_price,
  f.sales_value,
  f.lost_sales_value,
  ROUND(f.units_sold * p.unit_cost, 2)      AS cost_of_sales,
  f.opening_stock                           AS store_opening_stock,
  f.delivered_units                         AS store_delivered_units,
  f.ordered_units                           AS store_ordered_units,
  f.inbound_units                           AS store_inbound_units,
  f.waste_units                             AS store_waste_units,
  f.waste_cost                              AS store_waste_cost,
  f.closing_stock                           AS store_closing_stock,
  f.on_promo_flag,
  f.oos_flag,
  w.max_temp_c,
  w.temp_anomaly_c,
  CAST(NULL AS SIGNED)                      AS dc_opening_stock,
  CAST(NULL AS SIGNED)                      AS dc_received_units,
  CAST(NULL AS SIGNED)                      AS dc_store_order_units,
  CAST(NULL AS SIGNED)                      AS dc_dispatched_units,
  CAST(NULL AS SIGNED)                      AS dc_waste_units,
  CAST(NULL AS DECIMAL(10,2))               AS dc_waste_cost,
  CAST(NULL AS SIGNED)                      AS dc_closing_stock,
  CAST(NULL AS SIGNED)                      AS dc_on_order_units,
  CAST(NULL AS SIGNED)                      AS dc_operational_flag,
  CAST(NULL AS CHAR(10) CHARACTER SET utf8mb4) COLLATE utf8mb4_unicode_ci AS po_number,
  CAST(NULL AS SIGNED)                      AS po_line,
  CAST(NULL AS SIGNED)                      AS po_line_count,
  CAST(NULL AS DATE)                        AS po_order_date,
  CAST(NULL AS DATE)                        AS po_promised_date,
  CAST(NULL AS DATE)                        AS po_actual_delivery_date,
  CAST(NULL AS SIGNED)                      AS po_qty_ordered,
  CAST(NULL AS SIGNED)                      AS po_qty_received,
  CAST(NULL AS SIGNED)                      AS po_delay_days,
  CAST(NULL AS SIGNED)                      AS on_time_flag,
  CAST(NULL AS SIGNED)                      AS in_full_flag,
  CAST(NULL AS SIGNED)                      AS otif_flag,
  CAST(NULL AS CHAR(25) CHARACTER SET utf8mb4) COLLATE utf8mb4_unicode_ci AS po_status,
  CAST(NULL AS DECIMAL(11,2))               AS po_ordered_value,
  CAST(NULL AS DECIMAL(11,2))               AS po_received_value,
  CAST(NULL AS CHAR(8) CHARACTER SET utf8mb4) COLLATE utf8mb4_unicode_ci AS po_event_id
FROM fact_store_day f
JOIN dim_store s   ON s.store_id = f.store_id
JOIN dim_product p ON p.product_id = f.product_id
LEFT JOIN fact_weather_day w ON w.date_key = f.date_key AND w.region = s.region

UNION ALL

SELECT
  'DC', g.date_key, NULL, g.dc_id, g.product_id, NULL,
  NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  g.opening_stock, g.received_units, g.store_order_units, g.dispatched_units, g.waste_units, g.waste_cost,
  g.closing_stock, g.on_order_units, g.dc_operational_flag,
  NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL
FROM fact_dc_day g

UNION ALL

SELECT
  'Purchase Order', po.promised_date, NULL, po.dc_id, po.product_id, NULL,
  NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  po.po_number, po.po_line, 1, po.order_date, po.promised_date, po.actual_delivery_date,
  po.qty_ordered, po.qty_received, po.delay_days, po.on_time_flag, po.in_full_flag, po.otif_flag,
  po.status, po.line_value, po.received_value, po.event_id
FROM fact_purchase_order_line po
"""


def read_env(path):
    vals = {}
    if path and os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                vals[k.strip()] = v.strip().strip('"').strip("'")
    vals.update({k: v for k, v in os.environ.items() if k.startswith("MYSQL_")})
    return vals


def connect(env, database):
    base = dict(host=env["MYSQL_HOST"], port=int(env.get("MYSQL_PORT", 3306)), user=env["MYSQL_USER"],
                password=env["MYSQL_PASSWORD"], database=database, charset="utf8mb4",
                connect_timeout=20, read_timeout=600)
    mode = env.get("MYSQL_SSL", "auto").lower()
    attempts = {"auto": ["tls", "plain"], "require": ["tls"], "verify": ["verify"], "disable": ["plain"]}[mode]
    last = None
    for m in attempts:
        kw = dict(base)
        if m == "tls":
            kw["ssl"] = {"check_hostname": False, "verify_mode": ssl.CERT_NONE}
        elif m == "verify":
            kw["ssl"] = {"ca": env["MYSQL_SSL_CA"]}
        try:
            return pymysql.connect(**kw)
        except pymysql.err.OperationalError as e:
            last = e
            if e.args and e.args[0] in (1044, 1045, 1049):   # access denied / unknown database
                raise
    raise last


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", default=os.path.join(HERE, ".env"))
    ap.add_argument("--database", help="override MYSQL_DATABASE")
    ap.add_argument("--skip-check", action="store_true", help="skip the reconciliation counts (about 30 seconds)")
    a = ap.parse_args()

    env = read_env(a.env)
    missing = [k for k in ("MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD") if not env.get(k)]
    if missing:
        sys.exit(f"Missing {', '.join(missing)}. Put them in {a.env} or set environment variables.")
    database = a.database or env.get("MYSQL_DATABASE", "meadowvale_supply_chain")

    print(f"Connecting to {env['MYSQL_HOST']} / {database} ...")
    try:
        conn = connect(env, database)
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Could not connect: {e}")
    cur = conn.cursor()
    cur.execute("SELECT VERSION()")
    print(f"  MySQL {cur.fetchone()[0]}")

    for t in ("fact_store_day", "fact_dc_day", "fact_purchase_order_line", "dim_store", "dim_product", "fact_weather_day"):
        cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = %s AND table_name = %s", (database, t))
        if not cur.fetchone()[0]:
            sys.exit(f"Table {t} not found in {database}. Load the data first (build_all.py).")

    print("Creating view vw_fact_supply_chain ...")
    cur.execute(VIEW_SQL)
    conn.commit()
    print("  done")

    if not a.skip_check:
        print("Reconciling the view against the source tables (about 30 seconds) ...")
        t0 = time.time()
        cur.execute("SELECT fact_source, COUNT(*), SUM(sales_value) FROM vw_fact_supply_chain GROUP BY fact_source")
        got = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
        expected = {}
        for src, tbl in (("Store", "fact_store_day"), ("DC", "fact_dc_day"), ("Purchase Order", "fact_purchase_order_line")):
            cur.execute(f"SELECT COUNT(*) FROM `{tbl}`")
            expected[src] = cur.fetchone()[0]
        cur.execute("SELECT SUM(sales_value) FROM fact_store_day")
        sales = cur.fetchone()[0]
        ok = True
        for src, n in expected.items():
            vn = got.get(src, (0, None))[0]
            flag = "OK" if vn == n else "MISMATCH"
            ok &= vn == n
            print(f"  {src:15s} view {vn:>10,}  table {n:>10,}  {flag}")
        vs = got.get("Store", (0, 0))[1]
        sales_ok = vs is not None and sales is not None and abs(float(vs) - float(sales)) < 0.01
        ok &= sales_ok
        print(f"  Store sales     view £{float(vs or 0):,.2f}  table £{float(sales or 0):,.2f}  {'OK' if sales_ok else 'MISMATCH'}")
        print(f"  ({time.time() - t0:.0f}s)")
        if not ok:
            sys.exit("Reconciliation failed: check the source tables.")
    total = sum(v[0] for v in got.values()) if not a.skip_check else None
    conn.close()
    print("Done." + (f" vw_fact_supply_chain returns {total:,} rows." if total else "")
          + " Next: register it as a dataset in Qlik Cloud.")


if __name__ == "__main__":
    main()
