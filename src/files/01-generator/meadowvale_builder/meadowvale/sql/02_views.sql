-- Helper views for ad hoc SQL, MCP / agent access and the Qlik what-if scenario.
USE meadowvale_supply_chain;

-- One wide, readable row per store x product x day.
CREATE OR REPLACE VIEW vw_store_day_enriched AS
SELECT f.date_key, d.calendar_month, d.week_start_date, d.day_name, d.event_id, e.event_name,
       s.store_id, s.store_name, s.store_format, s.region, s.dc_id, s.dc_name,
       p.product_id, p.product_name, p.category, p.subcategory, p.pack_type,
       p.supplier_id, sp.supplier_name, sp.country AS supplier_country,
       f.forecast_units, f.demand_units, f.units_sold, f.lost_units, f.sales_value, f.lost_sales_value,
       f.opening_stock, f.delivered_units, f.waste_units, f.waste_cost, f.closing_stock,
       f.on_promo_flag, f.promo_id, f.oos_flag, f.store_open_flag,
       w.max_temp_c, w.temp_anomaly_c
FROM fact_store_day f
JOIN dim_date d      ON d.date_key = f.date_key
JOIN dim_store s     ON s.store_id = f.store_id
JOIN dim_product p   ON p.product_id = f.product_id
JOIN dim_supplier sp ON sp.supplier_id = p.supplier_id
LEFT JOIN dim_event e ON e.event_id = d.event_id
LEFT JOIN fact_weather_day w ON w.date_key = f.date_key AND w.region = s.region;

-- Latest stock position with 28-day run rate and days of cover (base for the what-if scenario).
-- store_days_cover includes tomorrow's inbound delivery (already dispatched by the DC), so it reflects true cover.
CREATE OR REPLACE VIEW vw_current_stock_position AS
SELECT f.date_key AS position_date, s.store_id, s.store_name, s.store_format, s.region, s.dc_id, s.dc_name,
       p.product_id, p.product_name, p.category, p.subcategory, p.supplier_id, sp.supplier_name,
       f.closing_stock AS store_stock_units,
       f.inbound_units,
       f.closing_stock + f.inbound_units AS store_stock_incl_inbound_units,
       ROUND(r.avg_daily_sales_28d, 2) AS avg_daily_sales_28d,
       ROUND(r.avg_daily_demand_28d, 2) AS avg_daily_demand_28d,
       ROUND((f.closing_stock + f.inbound_units) / NULLIF(r.avg_daily_demand_28d, 0), 2) AS store_days_cover,
       r.oos_days_28d,
       g.closing_stock AS dc_stock_units,
       g.on_order_units AS dc_on_order_units,
       ROUND(g.closing_stock / NULLIF(dr.avg_daily_dispatch_28d, 0), 2) AS dc_days_cover,
       p.unit_price, p.unit_cost
FROM fact_store_day f
JOIN dim_store s     ON s.store_id = f.store_id
JOIN dim_product p   ON p.product_id = f.product_id
JOIN dim_supplier sp ON sp.supplier_id = p.supplier_id
JOIN (SELECT store_id, product_id,
             AVG(units_sold) AS avg_daily_sales_28d,
             AVG(demand_units) AS avg_daily_demand_28d,
             SUM(oos_flag) AS oos_days_28d
      FROM fact_store_day
      WHERE date_key > (SELECT MAX(date_key) FROM fact_store_day) - INTERVAL 28 DAY AND store_open_flag = 1
      GROUP BY store_id, product_id) r
  ON r.store_id = f.store_id AND r.product_id = f.product_id
JOIN fact_dc_day g   ON g.date_key = f.date_key AND g.dc_id = s.dc_id AND g.product_id = f.product_id
JOIN (SELECT dc_id, product_id, AVG(dispatched_units) AS avg_daily_dispatch_28d
      FROM fact_dc_day
      WHERE date_key > (SELECT MAX(date_key) FROM fact_store_day) - INTERVAL 28 DAY
      GROUP BY dc_id, product_id) dr
  ON dr.dc_id = s.dc_id AND dr.product_id = f.product_id
WHERE f.date_key = (SELECT MAX(date_key) FROM fact_store_day);

-- Supplier on-time-in-full by month (by promised delivery date).
CREATE OR REPLACE VIEW vw_supplier_otif_monthly AS
SELECT DATE_FORMAT(po.promised_date, '%Y-%m') AS promised_month,
       sp.supplier_id, sp.supplier_name, sp.country, sp.contracted_otif_pct,
       COUNT(*) AS po_lines,
       ROUND(100 * AVG(po.on_time_flag), 1) AS on_time_pct,
       ROUND(100 * AVG(po.in_full_flag), 1) AS in_full_pct,
       ROUND(100 * AVG(po.otif_flag), 1) AS otif_pct,
       ROUND(100 * SUM(po.qty_received) / SUM(po.qty_ordered), 1) AS case_fill_pct,
       ROUND(AVG(po.delay_days), 2) AS avg_delay_days,
       SUM(po.status IN ('Cancelled by supplier', 'Rejected - DC closed')) AS failed_lines
FROM fact_purchase_order_line po
JOIN dim_supplier sp ON sp.supplier_id = po.supplier_id
WHERE po.status <> 'Open'
GROUP BY promised_month, sp.supplier_id, sp.supplier_name, sp.country, sp.contracted_otif_pct;

-- Availability, lost sales and waste for each event window vs the 28 days before, by DC network.
CREATE OR REPLACE VIEW vw_event_impact_by_dc AS
SELECT e.event_id, e.event_name, e.event_type, e.start_date, COALESCE(e.end_date, DATE '2026-09-30') AS end_date,
       s.dc_id, s.dc_name,
       ROUND(100 * (1 - AVG(CASE WHEN f.date_key >= e.start_date THEN f.oos_flag END)), 1) AS availability_pct_during,
       ROUND(100 * (1 - AVG(CASE WHEN f.date_key <  e.start_date THEN f.oos_flag END)), 1) AS availability_pct_prior_28d,
       ROUND(SUM(CASE WHEN f.date_key >= e.start_date THEN f.lost_sales_value ELSE 0 END), 0) AS lost_sales_gbp_during,
       ROUND(SUM(CASE WHEN f.date_key >= e.start_date THEN f.waste_cost ELSE 0 END), 0) AS store_waste_gbp_during
FROM dim_event e
JOIN fact_store_day f
  ON f.date_key BETWEEN e.start_date - INTERVAL 28 DAY AND COALESCE(e.end_date, DATE '2026-09-30')
 AND f.store_open_flag = 1
JOIN dim_store s ON s.store_id = f.store_id
WHERE e.status <> 'Planned'
GROUP BY e.event_id, e.event_name, e.event_type, e.start_date, e.end_date, s.dc_id, s.dc_name;
