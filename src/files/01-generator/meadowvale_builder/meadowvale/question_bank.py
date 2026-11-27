"""Question bank: SQL-verified expected answers plus document, hybrid and agentic prompts (answers templated from figures)."""
import csv, os
import pymysql
from .docs import gbp as _gbp, pct as _pct

Q = []  # (section, question, sql, formatter, fig_key, note)

def q(section, question, sql, fmt, key=None, note=""):
    Q.append((section, question, sql.strip(), fmt, key, note))

L12 = "f.date_key BETWEEN '2025-10-01' AND '2026-09-30'"
Q = []  # (section, question, sql, formatter, fig_key)

def q(section, question, sql, fmt, key=None, note=""):
    Q.append((section, question, sql.strip(), fmt, key, note))

gbp = lambda v: f"£{float(v):,.0f}"
pct = lambda v: f"{100*float(v):.1f}%"

# ---------------------------------------------------------------- Sales & demand
q("Sales & demand", "What were total sales in the last 12 months (Oct 2025 to Sep 2026)?",
  f"SELECT SUM(sales_value) v FROM fact_store_day f WHERE {L12}", lambda r: gbp(r[0]["v"]), "sales_l12")
q("Sales & demand", "Which subcategory had the highest sales in the last 12 months?",
  f"""SELECT p.subcategory, SUM(f.sales_value) v FROM fact_store_day f JOIN dim_product p USING(product_id)
      WHERE {L12} GROUP BY p.subcategory ORDER BY v DESC LIMIT 3""",
  lambda r: "; ".join(f"{x['subcategory']} {gbp(x['v'])}" for x in r))
q("Sales & demand", "How did berry sales in July 2026 compare with July 2025?",
  """SELECT YEAR(f.date_key) y, SUM(f.sales_value) v FROM fact_store_day f JOIN dim_product p USING(product_id)
     WHERE p.subcategory='Berries' AND MONTH(f.date_key)=7 GROUP BY y ORDER BY y""",
  lambda r: f"July 2025 {gbp(r[0]['v'])} vs July 2026 {gbp(r[1]['v'])} ({100*(float(r[1]['v'])/float(r[0]['v'])-1):+.1f}%)")
q("Sales & demand", "Which store had the highest sales in September 2026?",
  """SELECT s.store_name, SUM(f.sales_value) v FROM fact_store_day f JOIN dim_store s USING(store_id)
     WHERE f.date_key BETWEEN '2026-09-01' AND '2026-09-30' GROUP BY s.store_name ORDER BY v DESC LIMIT 3""",
  lambda r: "; ".join(f"{x['store_name']} {gbp(x['v'])}" for x in r))
q("Sales & demand", "What share of sales was made on promotion in the last 12 months?",
  f"SELECT SUM(CASE WHEN on_promo_flag=1 THEN sales_value END)/SUM(sales_value) v FROM fact_store_day f WHERE {L12}",
  lambda r: pct(r[0]["v"]))
q("Sales & demand", "What is forecast accuracy for Chilled Dairy vs Fresh Produce (last 12 months)?",
  f"""SELECT p.category, 1-SUM(ABS(f.forecast_units-f.demand_units))/SUM(f.demand_units) v,
     SUM(f.forecast_units)/SUM(f.demand_units)-1 b FROM fact_store_day f JOIN dim_product p USING(product_id)
     WHERE {L12} AND f.store_open_flag=1 GROUP BY p.category""",
  lambda r: "; ".join(f"{x['category']} accuracy {pct(x['v'])}, bias {100*float(x['b']):+.1f}%" for x in r))
q("Sales & demand", "How much does milk demand per store rise on days over 28C?",
  """SELECT CASE WHEN w.max_temp_c>=28 THEN 'hot' ELSE 'normal' END band, AVG(t.u) v FROM
     (SELECT f.date_key, f.store_id, SUM(f.demand_units) u FROM fact_store_day f JOIN dim_product p USING(product_id)
      WHERE p.subcategory='Milk' AND MONTH(f.date_key) IN (6,7,8) AND f.store_open_flag=1 GROUP BY f.date_key, f.store_id) t
     JOIN dim_store s USING(store_id) JOIN fact_weather_day w ON w.date_key=t.date_key AND w.region=s.region GROUP BY band""",
  lambda r: (lambda d: f"{d['hot']:.0f} units/store/day on 28C+ days vs {d['normal']:.0f} on other summer days ({100*(d['hot']/d['normal']-1):+.0f}%)")({x['band']: float(x['v']) for x in r}),
  note="Customer demand, June to August, both summers")

# ---------------------------------------------------------------- Availability
q("Availability", "What was on-shelf availability over the last 12 months?",
  f"SELECT 1-SUM(oos_flag)/SUM(store_open_flag) v FROM fact_store_day f WHERE {L12}", lambda r: pct(r[0]["v"]), "avail_l12")
q("Availability", "Which store format has the worst availability?",
  f"""SELECT s.store_format, 1-SUM(f.oos_flag)/SUM(f.store_open_flag) v FROM fact_store_day f JOIN dim_store s USING(store_id)
      WHERE {L12} GROUP BY s.store_format ORDER BY v""",
  lambda r: "; ".join(f"{x['store_format']} {pct(x['v'])}" for x in r), "avail_format")
q("Availability", "Which 5 stores had the most stockout days in 2026 (Jan to Sep)?",
  """SELECT s.store_name, SUM(f.oos_flag) v FROM fact_store_day f JOIN dim_store s USING(store_id)
     WHERE f.date_key BETWEEN '2026-01-01' AND '2026-09-30' GROUP BY s.store_name ORDER BY v DESC LIMIT 5""",
  lambda r: "; ".join(f"{x['store_name']} ({x['v']:,})" for x in r))
q("Availability", "Which stores ran out of Semi-Skimmed Milk 4 pints most often in July 2026?",
  """SELECT s.store_name, SUM(f.oos_flag) v FROM fact_store_day f JOIN dim_store s USING(store_id) JOIN dim_product p USING(product_id)
     WHERE p.product_name='Semi-Skimmed Milk 4 pints' AND f.date_key BETWEEN '2026-07-01' AND '2026-07-31'
     GROUP BY s.store_name ORDER BY v DESC LIMIT 3""",
  lambda r: "; ".join(f"{x['store_name']} ({x['v']} days)" for x in r))
q("Availability", "How much revenue was lost to stockouts in the last 12 months?",
  f"SELECT SUM(lost_sales_value) v, SUM(lost_sales_value)/(SUM(sales_value)+SUM(lost_sales_value)) p FROM fact_store_day f WHERE {L12}",
  lambda r: f"{gbp(r[0]['v'])} ({pct(r[0]['p'])} of potential sales)", "lost_l12")

# ---------------------------------------------------------------- Events
q("Disruption events", "How much revenue did we lose during the North DC outage?",
  """SELECT SUM(CASE WHEN f.date_key<='2025-11-21' THEN lost_sales_value END) a, SUM(lost_sales_value) b
     FROM fact_store_day f JOIN dim_store s USING(store_id) WHERE s.dc_id='DC01' AND f.date_key BETWEEN '2025-11-17' AND '2025-11-24'""",
  lambda r: f"{gbp(r[0]['a'])} at North DC stores during the outage (17-21 Nov 2025); {gbp(r[0]['b'])} including the recovery to 24 Nov",
  "ev01_lost", "North DC stores only")
q("Disruption events", "What was availability at North DC stores during the outage compared with the 4 weeks before?",
  """SELECT 1-SUM(CASE WHEN f.date_key>='2025-11-17' THEN oos_flag END)/SUM(CASE WHEN f.date_key>='2025-11-17' THEN store_open_flag END) d,
            1-SUM(CASE WHEN f.date_key<'2025-11-17' THEN oos_flag END)/SUM(CASE WHEN f.date_key<'2025-11-17' THEN store_open_flag END) p
     FROM fact_store_day f JOIN dim_store s USING(store_id) WHERE s.dc_id='DC01' AND f.date_key BETWEEN '2025-10-20' AND '2025-11-21'""",
  lambda r: f"{pct(r[0]['d'])} during vs {pct(r[0]['p'])} in the prior 4 weeks", "ev01_avail")
q("Disruption events", "How much stock was written off at the North DC during the outage?",
  """SELECT SUM(CASE WHEN date_key BETWEEN '2025-11-17' AND '2025-11-23' THEN waste_cost END) a,
            SUM(CASE WHEN date_key BETWEEN '2025-10-13' AND '2025-11-09' THEN waste_cost END)/4 b
     FROM fact_dc_day WHERE dc_id='DC01'""",
  lambda r: f"{gbp(r[0]['a'])} in the outage week (17-23 Nov) vs a normal week of about {gbp(r[0]['b'])}", "ev01_waste")
q("Disruption events", "How many supplier deliveries were turned away during the North DC outage?",
  "SELECT COUNT(*) n, SUM(line_value) v FROM fact_purchase_order_line WHERE status='Rejected - DC closed'",
  lambda r: f"{r[0]['n']:,} PO lines worth {gbp(r[0]['v'])} at cost", "ev01_rejected")
q("Disruption events", "What was the case fill rate for Spanish suppliers before and during the Iberian disruption?",
  """SELECT CASE WHEN po.promised_date BETWEEN '2026-03-09' AND '2026-03-29' THEN 'during' ELSE 'feb' END w,
            SUM(qty_received)/SUM(qty_ordered) v, AVG(otif_flag) o
     FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
     WHERE s.country='Spain' AND (po.promised_date BETWEEN '2026-02-01' AND '2026-02-28' OR po.promised_date BETWEEN '2026-03-09' AND '2026-03-29')
     GROUP BY w""",
  lambda r: (lambda d: f"Case fill {pct(d['feb']['v'])} in Feb 2026 vs {pct(d['during']['v'])} during the disruption; OTIF {pct(d['feb']['o'])} vs {pct(d['during']['o'])}")({x['w']: x for x in r}),
  "ev02_fill")
q("Disruption events", "Which DC was hit hardest by the Iberian freight disruption?",
  """SELECT s.dc_name, 1-SUM(f.oos_flag)/SUM(f.store_open_flag) v, SUM(f.lost_sales_value) l
     FROM fact_store_day f JOIN dim_store s USING(store_id) JOIN dim_product p USING(product_id)
     WHERE p.supplier_id IN ('SUP01','SUP02','SUP03','SUP04') AND f.date_key BETWEEN '2026-03-09' AND '2026-04-02'
     GROUP BY s.dc_name ORDER BY v""",
  lambda r: "; ".join(f"{x['dc_name']} availability {pct(x['v'])}, lost {gbp(x['l'])}" for x in r), "ev02_dc",
  "Products from the four affected suppliers, 9 Mar to 2 Apr 2026 (includes the knock-on week)")
q("Disruption events", "How much revenue did the Big Pot Yoghurt Fortnight lose to stockouts?",
  """SELECT SUM(f.lost_sales_value) l, SUM(f.sales_value) s, 1-SUM(f.oos_flag)/SUM(f.store_open_flag) a
     FROM fact_store_day f JOIN dim_product p USING(product_id)
     WHERE p.pack_type='Big Pot' AND f.date_key BETWEEN '2026-05-04' AND '2026-05-17'""",
  lambda r: f"{gbp(r[0]['l'])} lost vs {gbp(r[0]['s'])} sold; Big Pot availability {pct(r[0]['a'])}", "ev03")
q("Disruption events", "What was the forecast bias on Big Pot yoghurts during the promotion?",
  """SELECT SUM(f.forecast_units)/SUM(f.demand_units)-1 b FROM fact_store_day f JOIN dim_product p USING(product_id)
     WHERE p.pack_type='Big Pot' AND f.date_key BETWEEN '2026-05-04' AND '2026-05-17'""",
  lambda r: f"{100*float(r[0]['b']):+.0f}% (forecast well below demand)", "ev03_bias")
q("Disruption events", "Which subcategories saw the biggest drop in availability during the July 2026 heatwave?",
  """SELECT * FROM (SELECT p.subcategory,
       1-SUM(CASE WHEN f.date_key>='2026-07-13' THEN f.oos_flag END)/SUM(CASE WHEN f.date_key>='2026-07-13' THEN f.store_open_flag END) d,
       1-SUM(CASE WHEN f.date_key<'2026-07-13' THEN f.oos_flag END)/SUM(CASE WHEN f.date_key<'2026-07-13' THEN f.store_open_flag END) b
     FROM fact_store_day f JOIN dim_product p USING(product_id)
     WHERE f.date_key BETWEEN '2026-06-15' AND '2026-07-22' GROUP BY p.subcategory) t ORDER BY d-b LIMIT 4""",
  lambda r: "; ".join(f"{x['subcategory']} {pct(x['b'])} -> {pct(x['d'])}" for x in r), "ev04_sub")
q("Disruption events", "Which region was hit hardest by the heatwave?",
  """SELECT s.region, SUM(f.lost_sales_value) l, 1-SUM(f.oos_flag)/SUM(f.store_open_flag) a, MAX(w.max_temp_c) t
     FROM fact_store_day f JOIN dim_store s USING(store_id) JOIN fact_weather_day w ON w.date_key=f.date_key AND w.region=s.region
     WHERE f.date_key BETWEEN '2026-07-13' AND '2026-07-22' GROUP BY s.region ORDER BY l DESC""",
  lambda r: "; ".join(f"{x['region']} lost {gbp(x['l'])}, availability {pct(x['a'])}, peak {float(x['t']):.1f}C" for x in r), "ev04_region")
q("Disruption events", "Which products are affected by the Souss Valley labour shortage and how bad is it?",
  """SELECT p.product_name, 1-SUM(f.oos_flag)/SUM(f.store_open_flag) a, SUM(f.lost_sales_value) l
     FROM fact_store_day f JOIN dim_product p USING(product_id)
     WHERE p.supplier_id='SUP04' AND f.date_key BETWEEN '2026-09-18' AND '2026-09-30' GROUP BY p.product_name ORDER BY a""",
  lambda r: "; ".join(f"{x['product_name']} availability {pct(x['a'])}, lost {gbp(x['l'])}" for x in r), "ev05")

# ---------------------------------------------------------------- Suppliers
q("Suppliers", "Which supplier has the worst OTIF over the last 12 months, and what is its target?",
  """SELECT s.supplier_name, AVG(po.otif_flag) o, s.contracted_otif_pct t FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
     WHERE po.promised_date BETWEEN '2025-10-01' AND '2026-09-30' AND po.status<>'Open' GROUP BY s.supplier_name, s.contracted_otif_pct ORDER BY o LIMIT 3""",
  lambda r: "; ".join(f"{x['supplier_name']} {pct(x['o'])} vs {float(x['t']):.0f}% target" for x in r), "otif_worst")
q("Suppliers", "Which suppliers met their OTIF target in 2026 (Jan to Sep)?",
  """SELECT s.supplier_name, AVG(po.otif_flag) o, s.contracted_otif_pct t FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
     WHERE po.promised_date BETWEEN '2026-01-01' AND '2026-09-30' AND po.status<>'Open' GROUP BY s.supplier_name, s.contracted_otif_pct
     HAVING o*100 >= t ORDER BY o DESC""",
  lambda r: ("; ".join(f"{x['supplier_name']} {pct(x['o'])} (target {float(x['t']):.0f}%)" for x in r)) or "None", "otif_met")
q("Suppliers", "What is Souss Valley Growers' OTIF in September 2026 compared with August?",
  """SELECT DATE_FORMAT(promised_date,'%Y-%m') m, AVG(otif_flag) o, AVG(delay_days) d FROM fact_purchase_order_line
     WHERE supplier_id='SUP04' AND promised_date BETWEEN '2026-08-01' AND '2026-09-30' AND status<>'Open' GROUP BY m ORDER BY m""",
  lambda r: f"August {pct(r[0]['o'])} vs September {pct(r[1]['o'])} (avg delay {float(r[0]['d']):.2f} vs {float(r[1]['d']):.2f} days)", "souss_otif")
q("Suppliers", "How many purchase order lines are overdue at the end of September 2026?",
  """SELECT s.supplier_name, COUNT(*) n FROM fact_purchase_order_line po JOIN dim_supplier s USING(supplier_id)
     WHERE po.status='Open' AND po.promised_date<='2026-09-30' GROUP BY s.supplier_name ORDER BY n DESC""",
  lambda r: f"{sum(x['n'] for x in r):,} lines: " + "; ".join(f"{x['supplier_name']} {x['n']}" for x in r[:4]), "overdue")

# ---------------------------------------------------------------- Waste & inventory
q("Waste & inventory", "What is waste as a % of sales by category (last 12 months)?",
  f"""SELECT p.category, (SUM(f.waste_cost) + MAX(d.w)) / SUM(f.sales_value) v FROM fact_store_day f JOIN dim_product p USING(product_id)
      JOIN (SELECT p2.category, SUM(g.waste_cost) w FROM fact_dc_day g JOIN dim_product p2 USING(product_id)
            WHERE g.date_key BETWEEN '2025-10-01' AND '2026-09-30' GROUP BY p2.category) d ON d.category=p.category
      WHERE {L12} GROUP BY p.category""",
  lambda r: "; ".join(f"{x['category']} {pct(x['v'])}" for x in r), "waste_cat", "Store plus DC waste at cost")
q("Waste & inventory", "Which product has the highest store waste cost (last 12 months)?",
  f"""SELECT p.product_name, SUM(f.waste_cost) v FROM fact_store_day f JOIN dim_product p USING(product_id)
      WHERE {L12} GROUP BY p.product_name ORDER BY v DESC LIMIT 3""",
  lambda r: "; ".join(f"{x['product_name']} {gbp(x['v'])}" for x in r))
q("Waste & inventory", "How has availability of imported products at South DC stores changed since the lean safety stock policy started in January 2026?",
  """SELECT s.dc_name, YEAR(f.date_key) y, 1-SUM(f.oos_flag)/SUM(f.store_open_flag) v
     FROM fact_store_day f JOIN dim_store s USING(store_id) JOIN dim_product p USING(product_id)
     WHERE p.is_imported=1 AND MONTH(f.date_key) BETWEEN 1 AND 9 AND NOT (f.date_key BETWEEN '2026-03-09' AND '2026-04-05')
     GROUP BY s.dc_name, y ORDER BY s.dc_name, y""",
  lambda r: "; ".join(f"{x['dc_name']} {x['y']}: {pct(x['v'])}" for x in r), "lean",
  "Jan-Sep 2025 vs Jan-Sep 2026, excluding the Iberian disruption window so the policy effect is isolated")
q("Waste & inventory", "Which products have the least store cover right now?",
  """SELECT product_name, AVG(store_days_cover) c, AVG(dc_days_cover) d FROM vw_current_stock_position GROUP BY product_name ORDER BY c LIMIT 4""",
  lambda r: "; ".join(f"{x['product_name']} {float(x['c']):.2f} days in store, {float(x['d']):.2f} at DC" for x in r), "low_cover",
  "Position at close of 30 Sep 2026, including tomorrow's inbound delivery")

# ---------------------------------------------------------------- What-if
q("What-if & predictive", "If the Midlands DC is down for 3 days (the planned WMS upgrade), how many stores run out and how much revenue is at risk?",
  """SELECT COUNT(DISTINCT CASE WHEN store_days_cover<3 THEN store_id END) st,
            SUM(store_days_cover<3) n_lines, COUNT(*) total,
            SUM(GREATEST(0, 3-store_days_cover)*avg_daily_demand_28d*unit_price) l,
            FLOOR(MIN(store_days_cover))+1 first_day
     FROM vw_current_stock_position WHERE dc_id='DC02'""",
  lambda r: f"All {r[0]['st']} Midlands stores; {r[0]['n_lines']:,} of {r[0]['total']:,} store-product lines run out; about {gbp(r[0]['l'])} lost sales; first stockouts on day {r[0]['first_day']}",
  "ev06_whatif", "Qlik what-if measure with vWI_DC = Midlands DC, vWI_Days = 3")
q("What-if & predictive", "If Agro Levante stopped shipping for 5 days, what would we lose?",
  """SELECT SUM(GREATEST(0, 5 - (x.store_stock_incl_inbound_units + x.dc_stock_units*x.avg_daily_demand_28d/GREATEST(n.nd,0.01))/GREATEST(x.avg_daily_demand_28d,0.01))
                * x.avg_daily_demand_28d * x.unit_price) l
     FROM vw_current_stock_position x
     JOIN (SELECT dc_id, product_id, SUM(avg_daily_demand_28d) nd FROM vw_current_stock_position GROUP BY dc_id, product_id) n
       ON n.dc_id = x.dc_id AND n.product_id = x.product_id
     WHERE x.supplier_id='SUP01'""",
  lambda r: f"About {gbp(r[0]['l'])} of lost sales across 6 products", "agro_whatif",
  "Qlik what-if measure with vWI_Supplier = Agro Levante S.L., vWI_Days = 5")
q("What-if & predictive", "Which products are most at risk of stocking out next week?",
  "SELECT 1 x", lambda r: "Expect Qlik Predict to rank Blackberries 150g and Raspberries 150g (Souss Valley) far above everything else, then Baby Plum Tomatoes 325g, "
                          "with Express stores scoring roughly three times higher than Large stores. Main drivers: store format, DC days of cover, planned promotion, temperature outlook, subcategory, active disruption, supplier.",
  None, "From a reference gradient-boosting model on ml_stockout_training (holdout AUC about 0.71); exact scores will differ in Qlik Predict")

q("Data + documents (hybrid)", "What service credits are due from Agro Levante for the last 12 months?",
  """SELECT SUM(CASE WHEN promised_month='2026-03' THEN 0 ELSE LEAST(5, 0.5*GREATEST(0, 95-otif_pct))/100 * v END) c,
            SUM(CASE WHEN promised_month='2026-03' THEN 0 ELSE 1 END) m
     FROM (SELECT o.promised_month, o.otif_pct, SUM(po.received_value) v FROM vw_supplier_otif_monthly o
           JOIN fact_purchase_order_line po ON po.supplier_id=o.supplier_id AND DATE_FORMAT(po.promised_date,'%Y-%m')=o.promised_month
           WHERE o.supplier_id='SUP01' AND o.promised_month BETWEEN '2025-10' AND '2026-09' GROUP BY o.promised_month, o.otif_pct) t""",
  lambda r: f"About {gbp(r[0]['c'])}: the 5% cap applies in each of {int(r[0]['m'])} months (OTIF 10+ points below the 95% target); March 2026 is excluded as force majeure (Iberian blockades)",
  "agro_credits", "Needs the OTIF data plus the service-credit and force majeure terms in the Supplier Agreements Summary; credit base = received value at cost")



ML_QUESTION = "Which products are most at risk of stocking out next week?"


def static_sections(F):
    o = {k: (v, t) for k, v, t in F["otif_l12"]}
    agro, agro_t = o.get("Agro Levante S.L.", (0, 0.95))
    ev02 = "; ".join(f"{k} {_pct(a)}" for k, a, _ in F["ev02_dc"])
    big = min(F["ev03_dc"], key=lambda x: x[2])
    return {
     "Knowledge base only (answers are in the documents)": [
      ("What is our contingency plan if a DC goes offline?", "Playbook section 3: divert inbound loads to the nearest DC instead of rejecting them; failover from the nearest DC (Midlands can cover 25% of North DC chilled and 15% of produce volume for up to 5 days); direct-to-store milk from Pennine Dairies and Severn Vale Milk for Level 3 outages; for planned downtime, build 1.5 days of store cover on long-life lines.", "KB06"),
      ("What were the root causes of the Big Pot yoghurt stockouts?", "The promotion's uplift was never loaded into the forecast (left at 1.0 after the forecast lock); the promotion was agreed inside Attica Yoghurt's 6-day lead time; no low-cover alert for promoted lines.", "KB03"),
      ("Why did South DC cut its safety stock?", "The South DC Inventory Reduction Programme (from 5 Jan 2026) cut safety stock from 2.0 to 0.5 days to reduce working capital and DC waste, as a 12-month trial. A proposal to restore 1.5 days on imported lines is due for decision in October 2026.", "KB07, KB02"),
      ("Can we claim service credits from Souss Valley for September?", f"Yes. Labour shortages are not force majeure, so credits apply from 18 September: 0.5% of the month's invoice per point below the 92% target, capped at 5%. September OTIF was {_pct(F['ev05_otif_sep'])}" + (", so the 5% cap applies." if F['ev05_otif_sep'] <= 0.82 else "."), "KB05, KB08"),
      ("What triggers the heat protocol and what does it do?", "A Met Office forecast of 28C or more for 2+ consecutive days in a region. Forecast uplifts: milk +25%, yoghurt +40%, cream +30%, salad +30%, berries and stone fruit +20%; 72 hours' notice to dairy suppliers; Express stores prioritised for top-ups.", "KB06"),
      ("Who do I escalate a dairy supplier failure to?", "Gareth Pryce, Supplier Relationship Manager, Dairy. Level 3 incidents are declared by Helen Marsh, Head of Supply Chain.", "KB06"),
      ("What is the alternate source if Agro Levante cannot supply?", "Westland Glasshouse for tomatoes and peppers (year round); Cornish Leaf Co for lettuce (May to October).", "KB06"),
     ],
     "Data + documents (hybrid) - more": [
      ("Is Agro Levante meeting its contract, and what happens next?", f"No. OTIF is {_pct(agro)} over the last 12 months against a {agro_t*100:.0f}% target, below target in {F['agro_months_below']} of {F['agro_months']} months. It has been on an improvement plan since April 2026; lettuce and peppers go to re-tender if OTIF has not reached 85% by October 2026.", "Data + KB08"),
      ("How does the planned Midlands DC cut-over risk compare with the North DC cyber incident?", f"Unmitigated, a 3-day Midlands outage is projected at about {_gbp(F['ev06_lost'])} lost sales across {F['ev06_stores']} of {F['ev06_stores_total']} stores; the unplanned 5-day North DC outage cost {_gbp(F['ev01_lost'])} during the outage and {_gbp(F['ev01_lost_recovery'])} including recovery.", "Data (what-if) + KB01, KB09"),
      ("Is the South DC lean safety stock trial working?", f"Open question for analysis. Data: imported-product availability in South DC stores went from {_pct(F['lean'].get(('South DC', 2025), 0))} to {_pct(F['lean'].get(('South DC', 2026), 0))}; Iberian disruption availability by DC: {ev02}; Big Pot promotion worst DC: {big[0]} ({_pct(big[2])}). Documents: the trial aimed to cut working capital and DC waste; decision due October 2026. A good answer weighs lost sales against the inventory saving.", "Data + KB02, KB07"),
     ],
     "Agentic prompts for Claude via the Qlik MCP server": [
      ("Prepare a briefing for the Midlands DC cut-over: size the risk, list the store-product lines that run out first, and recommend which mitigation options to approve.", "Uses vw_current_stock_position / the what-if measures, plus KB09 and KB06.", ""),
      ("Build a supplier scorecard for the quarterly review with Agro Levante, including service credits owed.", f"OTIF, case fill and delay trend by month; credits per the Supplier Agreements Summary (March 2026 excluded): about {_gbp(F['agro_credits'])}.", ""),
      ("Investigate why availability in South DC stores fell in 2026 and write a one-page recommendation on the lean safety stock trial.", "Should find the 5 Jan 2026 policy change, the event exposure, and the decision due in October.", ""),
      ("Using this week's stockout risk scores, draft the produce team's exceptions list with recommended actions.", "Should lead with the Souss Valley lines and use the alternate sources in the Playbook.", ""),
      ("If the heat protocol uplifts had applied in July 2026, roughly how much of the heatwave lost sales might we have avoided?", "Combines heatwave lost sales by subcategory with the protocol's uplift percentages; note dairy supplier surge capacity is a constraint.", ""),
      ("Create a sheet in the supply chain app showing weekly availability by DC with the disruption events highlighted.", "Exercises the MCP create-sheet / add-chart tools against the app.", ""),
     ],
    }


def run(conn, out_dir, F):
    cur = conn.cursor(pymysql.cursors.DictCursor)
    res = []
    for sec, ques, sql, fmt, key, note in Q:
        if ques == ML_QUESTION:
            ml = F.get("ml")
            if ml:
                ans = (f"Reference model (holdout AUC {ml['auc']:.2f}) ranks {', '.join(ml['top_products'][:3])} highest; "
                       f"Express stores score {ml['express_vs_large']:.1f}x Large stores. Main drivers: {', '.join(ml['drivers'][:5])}.")
            else:
                ans = "Expect the Souss Valley lines (raspberries, blackberries, baby plum tomatoes) to rank highest, and Express stores well above Large stores."
            note = "Reference gradient-boosting model on ml_stockout_training; exact scores will differ in Qlik Predict"
        else:
            cur.execute(sql)
            ans = fmt(cur.fetchall())
        res.append(dict(section=sec, question=ques, expected_answer=ans, note=note, sql=sql))
    with open(os.path.join(out_dir, "question_bank.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["section", "question", "expected_answer", "note", "sql"]); w.writeheader(); w.writerows(res)
    with open(os.path.join(out_dir, "question_bank.md"), "w", encoding="utf-8") as fh:
        fh.write("# Meadowvale Grocers - Question Bank\n\n")
        fh.write(f"Expected answers are computed by SQL against the MySQL database (data to {F['data_end']}). "
                 "Use them to check Qlik Answers, Insight Advisor or MCP responses. \"Last 12 months\" = 1 Oct 2025 to 30 Sep 2026. "
                 "The SQL for every data question is in question_bank.csv.\n")
        sec, n = None, 0
        for r in res:
            if r["section"] != sec:
                sec = r["section"]; fh.write(f"\n## {sec}\n\n| # | Question | Expected answer |\n|---|---|---|\n")
            n += 1
            ans = r["expected_answer"] + (f" *({r['note']})*" if r["note"] else "")
            fh.write(f"| {n} | {r['question']} | {ans.replace('|', '/')} |\n")
        for sec, items in static_sections(F).items():
            fh.write(f"\n## {sec}\n\n| # | Question | Expected answer / what good looks like | Source |\n|---|---|---|---|\n")
            for qq, aa, src in items:
                n += 1
                fh.write(f"| {n} | {qq} | {aa} | {src} |\n")
    return n
