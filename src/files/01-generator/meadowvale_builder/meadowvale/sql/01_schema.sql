-- =====================================================================================
-- Meadowvale Grocers - Retail Supply Chain demo database
-- Target: MySQL 8.0+ (also tested on MariaDB 10.11)
-- Fictional retailer: 30 stores, 3 DCs, 21 suppliers, 121 products (Fresh Produce, Chilled Dairy)
-- Daily data 2024-10-01 to 2026-09-30
-- =====================================================================================
CREATE DATABASE IF NOT EXISTS meadowvale_supply_chain
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE meadowvale_supply_chain;

SET FOREIGN_KEY_CHECKS = 0;
DROP VIEW IF EXISTS vw_event_impact_by_dc;
DROP VIEW IF EXISTS vw_supplier_otif_monthly;
DROP VIEW IF EXISTS vw_current_stock_position;
DROP VIEW IF EXISTS vw_store_day_enriched;
DROP TABLE IF EXISTS ml_stockout_scoring, ml_stockout_training, fact_weather_day, fact_purchase_order_line,
  fact_dc_day, fact_store_day, bridge_event_supplier, dim_promotion, dim_product, dim_supplier,
  dim_store, dim_dc, dim_date, dim_event;

-- ------------------------------------------------------------------ dimensions
CREATE TABLE dim_event (
  event_id              VARCHAR(8)   NOT NULL PRIMARY KEY,
  event_name            VARCHAR(80)  NOT NULL COMMENT 'Short name of the supply chain disruption or planned event',
  event_type            VARCHAR(60)  NOT NULL COMMENT 'DC Outage, Supplier / Transport Disruption, Weather / Demand Surge, Promotion Planning Failure, Planned DC Downtime',
  start_date            DATE         NOT NULL,
  end_date              DATE         NULL     COMMENT 'NULL while the event is ongoing',
  duration_days         SMALLINT     NOT NULL COMMENT 'Days from start to end (or to 2026-09-30 if ongoing)',
  status                VARCHAR(12)  NOT NULL COMMENT 'Closed, Ongoing or Planned',
  severity              VARCHAR(10)  NOT NULL COMMENT 'Critical, High, Medium',
  affected_dc_id        VARCHAR(4)   NULL,
  affected_region       VARCHAR(10)  NOT NULL COMMENT 'North, Midlands, South or All',
  affected_category     VARCHAR(20)  NOT NULL COMMENT 'Fresh Produce, Chilled Dairy or All',
  affected_supplier_ids VARCHAR(60)  NULL     COMMENT 'Comma separated; use bridge_event_supplier for joins',
  description           VARCHAR(600) NOT NULL
) ENGINE=InnoDB COMMENT='Log of supply chain disruptions and planned events';

CREATE TABLE dim_date (
  date_key           DATE        NOT NULL PRIMARY KEY,
  year               SMALLINT    NOT NULL,
  quarter            CHAR(2)     NOT NULL,
  year_quarter       CHAR(7)     NOT NULL,
  month_num          TINYINT     NOT NULL,
  month_name         VARCHAR(10) NOT NULL,
  calendar_month     CHAR(7)     NOT NULL COMMENT 'YYYY-MM',
  week_start_date    DATE        NOT NULL COMMENT 'Monday of the week',
  iso_week           TINYINT     NOT NULL,
  day_of_week_num    TINYINT     NOT NULL COMMENT '1 = Monday',
  day_name           VARCHAR(10) NOT NULL,
  is_weekend         TINYINT     NOT NULL,
  is_bank_holiday    TINYINT     NOT NULL COMMENT 'England and Wales bank holidays',
  holiday_name       VARCHAR(30) NULL,
  season             VARCHAR(6)  NOT NULL,
  is_christmas_peak  TINYINT     NOT NULL COMMENT '1 for 18-24 December',
  event_id           VARCHAR(8)  NULL     COMMENT 'Disruption event active on this date, if any',
  financial_year     CHAR(4)     NOT NULL COMMENT 'Financial year starting 1 March, e.g. FY26',
  KEY ix_date_event (event_id),
  CONSTRAINT fk_date_event FOREIGN KEY (event_id) REFERENCES dim_event(event_id)
) ENGINE=InnoDB COMMENT='Calendar';

CREATE TABLE dim_dc (
  dc_id                              VARCHAR(4)   NOT NULL PRIMARY KEY,
  dc_name                            VARCHAR(30)  NOT NULL COMMENT 'Distribution centre (warehouse) name',
  town                               VARCHAR(40)  NOT NULL,
  region                             VARCHAR(10)  NOT NULL,
  latitude                           DECIMAL(8,4) NOT NULL,
  longitude                          DECIMAL(8,4) NOT NULL,
  safety_stock_days                  DECIMAL(4,1) NOT NULL COMMENT 'Safety stock policy before 5 Jan 2026 (days of cover)',
  safety_stock_days_from_2026_01_05  DECIMAL(4,1) NOT NULL COMMENT 'Safety stock policy from 5 Jan 2026 (South DC lean programme)',
  lean_policy_note                   VARCHAR(80)  NULL
) ENGINE=InnoDB COMMENT='Distribution centres / warehouses';

CREATE TABLE dim_store (
  store_id                VARCHAR(4)   NOT NULL PRIMARY KEY,
  store_name              VARCHAR(40)  NOT NULL,
  town                    VARCHAR(40)  NOT NULL,
  region                  VARCHAR(10)  NOT NULL COMMENT 'North, Midlands, South',
  store_format            VARCHAR(10)  NOT NULL COMMENT 'Large (superstore), Metro (mid-size), Express (convenience)',
  dc_id                   VARCHAR(4)   NOT NULL COMMENT 'DC that replenishes this store',
  dc_name                 VARCHAR(30)  NOT NULL,
  latitude                DECIMAL(8,4) NOT NULL,
  longitude               DECIMAL(8,4) NOT NULL,
  sales_area_sqft         INT          NOT NULL,
  opened_year             SMALLINT     NOT NULL,
  store_cover_policy_days DECIMAL(4,2) NOT NULL COMMENT 'Target store stock cover in days',
  ranged_products         SMALLINT     NOT NULL COMMENT 'Number of products ranged in the store',
  KEY ix_store_dc (dc_id),
  CONSTRAINT fk_store_dc FOREIGN KEY (dc_id) REFERENCES dim_dc(dc_id)
) ENGINE=InnoDB COMMENT='Stores';

CREATE TABLE dim_supplier (
  supplier_id         VARCHAR(5)   NOT NULL PRIMARY KEY,
  supplier_name       VARCHAR(40)  NOT NULL,
  country             VARCHAR(20)  NOT NULL,
  origin_region       VARCHAR(50)  NOT NULL,
  supply_route        VARCHAR(60)  NOT NULL,
  lead_time_days      TINYINT      NOT NULL COMMENT 'Contracted days from order to delivery at DC',
  order_days          VARCHAR(30)  NOT NULL COMMENT 'Days of the week the DCs can order from this supplier',
  orders_per_week     TINYINT      NOT NULL,
  arrival_age_days    TINYINT      NOT NULL COMMENT 'Typical age of product (days since pack) on arrival at DC',
  contracted_otif_pct DECIMAL(4,1) NOT NULL COMMENT 'Contracted on-time-in-full target %',
  is_imported         TINYINT      NOT NULL
) ENGINE=InnoDB COMMENT='Suppliers';

CREATE TABLE dim_product (
  product_id            VARCHAR(4)   NOT NULL PRIMARY KEY,
  sku                   VARCHAR(10)  NOT NULL,
  product_name          VARCHAR(60)  NOT NULL,
  product_line          VARCHAR(50)  NOT NULL COMMENT 'Product name without pack size',
  category              VARCHAR(20)  NOT NULL COMMENT 'Fresh Produce or Chilled Dairy',
  subcategory           VARCHAR(30)  NOT NULL,
  pack_size             VARCHAR(20)  NOT NULL,
  pack_type             VARCHAR(10)  NOT NULL COMMENT 'Standard or Big Pot (large yoghurt pots)',
  supplier_id           VARCHAR(5)   NOT NULL,
  shelf_life_days       SMALLINT     NOT NULL COMMENT 'Total shelf life from pack date',
  case_pack             SMALLINT     NOT NULL COMMENT 'Units per case',
  unit_price            DECIMAL(6,2) NOT NULL COMMENT 'Regular retail price GBP',
  unit_cost             DECIMAL(6,2) NOT NULL COMMENT 'Cost price GBP',
  is_imported           TINYINT      NOT NULL,
  temperature_sensitive TINYINT      NOT NULL COMMENT '1 if demand rises noticeably in hot weather',
  UNIQUE KEY ux_sku (sku),
  KEY ix_product_supplier (supplier_id),
  CONSTRAINT fk_product_supplier FOREIGN KEY (supplier_id) REFERENCES dim_supplier(supplier_id)
) ENGINE=InnoDB COMMENT='Products';

CREATE TABLE dim_promotion (
  promo_id            VARCHAR(8)   NOT NULL PRIMARY KEY,
  product_id          VARCHAR(4)   NOT NULL,
  promo_name          VARCHAR(100) NOT NULL,
  mechanic            VARCHAR(20)  NOT NULL,
  start_date          DATE         NOT NULL,
  end_date            DATE         NOT NULL,
  discount_pct        DECIMAL(4,1) NOT NULL,
  planned_uplift      DECIMAL(4,2) NOT NULL COMMENT 'Sales uplift factor loaded into the forecast',
  uplift_in_forecast  TINYINT      NOT NULL COMMENT '0 = uplift missed by forecasting (Big Pot Fortnight)',
  is_national         TINYINT      NOT NULL,
  KEY ix_promo_product (product_id, start_date),
  CONSTRAINT fk_promo_product FOREIGN KEY (product_id) REFERENCES dim_product(product_id)
) ENGINE=InnoDB COMMENT='Promotions';

CREATE TABLE bridge_event_supplier (
  event_id    VARCHAR(8) NOT NULL,
  supplier_id VARCHAR(5) NOT NULL,
  PRIMARY KEY (event_id, supplier_id),
  CONSTRAINT fk_bes_event FOREIGN KEY (event_id) REFERENCES dim_event(event_id),
  CONSTRAINT fk_bes_supplier FOREIGN KEY (supplier_id) REFERENCES dim_supplier(supplier_id)
) ENGINE=InnoDB COMMENT='Which suppliers each event affected';

-- ------------------------------------------------------------------ facts
CREATE TABLE fact_store_day (
  date_key          DATE          NOT NULL,
  store_id          VARCHAR(4)    NOT NULL,
  product_id        VARCHAR(4)    NOT NULL,
  store_open_flag   TINYINT       NOT NULL COMMENT '0 on Christmas Day, and Easter Sunday for Large/Metro stores',
  forecast_units    DECIMAL(9,1)  NOT NULL COMMENT 'Replenishment forecast used for ordering',
  demand_units      INT           NOT NULL COMMENT 'Estimated customer demand including unmet demand',
  units_sold        INT           NOT NULL,
  lost_units        INT           NOT NULL COMMENT 'Unmet demand because the shelf was empty (lost sales units)',
  selling_price     DECIMAL(6,2)  NOT NULL COMMENT 'Price paid, after promotional discount',
  sales_value       DECIMAL(11,2) NOT NULL COMMENT 'Revenue GBP',
  lost_sales_value  DECIMAL(11,2) NOT NULL COMMENT 'Revenue lost to stockouts GBP',
  opening_stock     INT           NOT NULL,
  delivered_units   INT           NOT NULL COMMENT 'Units delivered from the DC this morning',
  ordered_units     INT           NOT NULL COMMENT 'Units the store ordered from the DC today (for tomorrow)',
  inbound_units     INT           NOT NULL COMMENT 'Units the DC dispatched today, arriving tomorrow morning',
  waste_units       INT           NOT NULL COMMENT 'Units written off (expired or damaged)',
  waste_cost        DECIMAL(10,2) NOT NULL COMMENT 'Waste at cost GBP',
  closing_stock     INT           NOT NULL,
  promo_id          VARCHAR(8)    NULL,
  on_promo_flag     TINYINT       NOT NULL,
  oos_flag          TINYINT       NOT NULL COMMENT '1 = out of stock at some point in the day (lost sales or zero closing stock)',
  PRIMARY KEY (date_key, store_id, product_id),
  KEY ix_fsd_store (store_id, date_key),
  KEY ix_fsd_product (product_id, date_key),
  KEY ix_fsd_promo (promo_id)
) ENGINE=InnoDB COMMENT='Daily store x product sales, stock, waste and availability';

CREATE TABLE fact_dc_day (
  date_key             DATE          NOT NULL,
  dc_id                VARCHAR(4)    NOT NULL,
  product_id           VARCHAR(4)    NOT NULL,
  opening_stock        INT           NOT NULL,
  received_units       INT           NOT NULL COMMENT 'Units received from suppliers',
  store_order_units    INT           NOT NULL COMMENT 'Units ordered by stores',
  dispatched_units     INT           NOT NULL COMMENT 'Units shipped to stores',
  waste_units          INT           NOT NULL COMMENT 'Units written off at the DC (too old to dispatch)',
  closing_stock        INT           NOT NULL,
  on_order_units       INT           NOT NULL COMMENT 'Open supplier purchase order units',
  waste_cost           DECIMAL(10,2) NOT NULL,
  store_fill_rate_pct  DECIMAL(5,1)  NULL     COMMENT 'Dispatched / store orders %',
  dc_operational_flag  TINYINT       NOT NULL COMMENT '0 when the DC was down',
  PRIMARY KEY (date_key, dc_id, product_id),
  KEY ix_fdd_dc (dc_id, date_key),
  KEY ix_fdd_product (product_id, date_key)
) ENGINE=InnoDB COMMENT='Daily DC x product stock flow';

CREATE TABLE fact_purchase_order_line (
  po_number             VARCHAR(10)   NOT NULL,
  po_line               SMALLINT      NOT NULL,
  supplier_id           VARCHAR(5)    NOT NULL,
  dc_id                 VARCHAR(4)    NOT NULL,
  product_id            VARCHAR(4)    NOT NULL,
  order_date            DATE          NOT NULL,
  promised_date         DATE          NOT NULL,
  actual_delivery_date  DATE          NULL     COMMENT 'NULL while the order is still open',
  qty_ordered           INT           NOT NULL,
  qty_received          INT           NOT NULL,
  delay_days            SMALLINT      NULL     COMMENT 'Actual minus promised delivery date',
  on_time_flag          TINYINT       NULL,
  in_full_flag          TINYINT       NULL,
  otif_flag             TINYINT       NULL     COMMENT '1 = on time and in full',
  status                VARCHAR(25)   NOT NULL,
  line_value            DECIMAL(11,2) NOT NULL COMMENT 'Ordered value at cost GBP',
  received_value        DECIMAL(11,2) NOT NULL,
  event_id              VARCHAR(8)    NULL     COMMENT 'Disruption event that affected this order, if any',
  PRIMARY KEY (po_number, po_line),
  KEY ix_po_supplier (supplier_id, promised_date),
  KEY ix_po_dc_product (dc_id, product_id, promised_date),
  KEY ix_po_event (event_id)
) ENGINE=InnoDB COMMENT='Supplier purchase order lines into DCs';

CREATE TABLE fact_weather_day (
  date_key          DATE         NOT NULL,
  region            VARCHAR(10)  NOT NULL,
  max_temp_c        DECIMAL(4,1) NOT NULL,
  normal_max_temp_c DECIMAL(4,1) NOT NULL COMMENT 'Seasonal normal maximum',
  temp_anomaly_c    DECIMAL(4,1) NOT NULL,
  is_heatwave       TINYINT      NOT NULL COMMENT '1 when max temp >= 28C',
  PRIMARY KEY (date_key, region)
) ENGINE=InnoDB COMMENT='Daily maximum temperature by region';

-- ------------------------------------------------------------------ ML datasets (Qlik Predict)
CREATE TABLE ml_stockout_training (
  row_id                          INT          NOT NULL PRIMARY KEY,
  snapshot_date                   DATE         NOT NULL COMMENT 'Monday the features were taken',
  store_id                        VARCHAR(4)   NOT NULL,
  product_id                      VARCHAR(4)   NOT NULL,
  store_format                    VARCHAR(10)  NOT NULL,
  region                          VARCHAR(10)  NOT NULL,
  dc_id                           VARCHAR(4)   NOT NULL,
  category                        VARCHAR(20)  NOT NULL,
  subcategory                     VARCHAR(30)  NOT NULL,
  supplier_id                     VARCHAR(5)   NOT NULL,
  supplier_country                VARCHAR(20)  NOT NULL,
  is_imported                     TINYINT      NOT NULL,
  shelf_life_days                 SMALLINT     NOT NULL,
  supplier_lead_time_days         TINYINT      NOT NULL,
  store_closing_stock             INT          NOT NULL,
  avg_daily_sales_28d             DECIMAL(9,2) NOT NULL,
  sales_volatility_cv_28d         DECIMAL(7,3) NOT NULL,
  store_days_cover                DECIMAL(6,2) NOT NULL,
  oos_days_last_28d               TINYINT      NOT NULL,
  dc_days_cover                   DECIMAL(6,2) NOT NULL,
  dc_on_order_days                DECIMAL(6,2) NOT NULL,
  dc_safety_stock_policy_days     DECIMAL(3,1) NOT NULL,
  supplier_otif_pct_8w            DECIMAL(5,1) NOT NULL,
  overdue_po_lines                SMALLINT     NOT NULL,
  promo_planned_next_7d           TINYINT      NOT NULL,
  promo_planned_uplift            DECIMAL(4,2) NOT NULL,
  forecast_max_temp_next_7d_c     DECIMAL(4,1) NOT NULL,
  forecast_temp_anomaly_next_7d_c DECIMAL(4,1) NOT NULL,
  known_disruption_active         TINYINT      NOT NULL,
  oos_days_next_7d                TINYINT      NOT NULL,
  stockout_next_7d                VARCHAR(3)   NOT NULL COMMENT 'Target: Yes / No',
  KEY ix_mlt_snap (snapshot_date)
) ENGINE=InnoDB COMMENT='Weekly snapshots with 7-day stockout outcome, for training';

CREATE TABLE ml_stockout_scoring LIKE ml_stockout_training;
ALTER TABLE ml_stockout_scoring
  DROP COLUMN oos_days_next_7d, DROP COLUMN stockout_next_7d,
  COMMENT = 'Latest snapshot (2026-09-28) to score for next-week stockout risk';

SET FOREIGN_KEY_CHECKS = 1;
