-- Unified fact view: stacks store, DC and purchase-order rows into one table with shared keys
-- (date_key, store_id, dc_id, product_id), exactly as the Qlik load script concatenates them.
-- This lets a Qlik data product or app relate all three to the same dimensions without loops.
-- Purchase-order rows are dated by PROMISED delivery date (the basis for supplier OTIF).
-- Compatible with MySQL 5.7.7+ and 8.0. Text columns pin utf8mb4_unicode_ci so the UNION works whatever
-- the connection's default collation is.
USE meadowvale_supply_chain;

CREATE OR REPLACE VIEW vw_fact_supply_chain AS
SELECT
  _utf8mb4'Store' COLLATE utf8mb4_unicode_ci AS fact_source,
  f.date_key,
  f.store_id,
  s.dc_id,
  f.product_id,
  f.promo_id,
  -- store measures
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
  -- DC measures
  CAST(NULL AS SIGNED)                      AS dc_opening_stock,
  CAST(NULL AS SIGNED)                      AS dc_received_units,
  CAST(NULL AS SIGNED)                      AS dc_store_order_units,
  CAST(NULL AS SIGNED)                      AS dc_dispatched_units,
  CAST(NULL AS SIGNED)                      AS dc_waste_units,
  CAST(NULL AS DECIMAL(10,2))               AS dc_waste_cost,
  CAST(NULL AS SIGNED)                      AS dc_closing_stock,
  CAST(NULL AS SIGNED)                      AS dc_on_order_units,
  CAST(NULL AS SIGNED)                      AS dc_operational_flag,
  -- purchase order measures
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
FROM fact_purchase_order_line po;
