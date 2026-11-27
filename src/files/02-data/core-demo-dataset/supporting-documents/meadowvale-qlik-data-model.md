# Meadowvale Grocers: Qlik data model

**Data product:** Delete Me, in the *Retail Supply Chain - Base Dataset* space on UKDemoSaaS
**Source:** 11 Parquet files from `build_all.py --csv-only` (default seed 20261022)
**Status:** 11 tables, 8 relationships, 46 measures, 26 dimensions. Not yet activated.
**Last reviewed:** 27 October 2026

Meadowvale Grocers is a fictional company created for demonstration.

## At a glance

The model is a **star schema**. One stacked fact table, `vw_fact_supply_chain`, sits in the middle. It holds store-day, DC-day and purchase-order rows, told apart by `fact_source`. Five dimensions join to it on single keys, two more hang off those dimensions, and two tables are deliberately left unlinked.

```mermaid
erDiagram
  dim_date ||--o{ vw_fact_supply_chain : "date_key"
  dim_store ||--o{ vw_fact_supply_chain : "store_id"
  dim_dc ||--o{ vw_fact_supply_chain : "dc_id"
  dim_product ||--o{ vw_fact_supply_chain : "product_id"
  dim_promotion |o--o{ vw_fact_supply_chain : "promo_id"
  dim_supplier ||--o{ dim_product : "supplier_id"
  dim_event |o--o{ dim_date : "event_id"
  dim_event ||--o{ bridge_event_supplier : "event_id"
```

Unlinked: `vw_current_stock_position` (what-if snapshot) and `fact_weather_day`.

Three rules keep the model free of loops and synthetic keys:

1. Every dimension joins on **one key**, and each key is shared only by the tables it should join.
2. Any other field that shares a name with a key is **qualified** (renamed `table.field`) so it does not link.
3. Snapshot and lookup tables that should not respond to selections are **islands**.

## Tables

| Table | Role | Grain (one row per) | Rows | Fields | Joins on |
|---|---|---|---:|---:|---|
| `vw_fact_supply_chain` | Fact | Store × product × day, DC × product × day, or purchase-order line | 2,610,553 | 51 | `date_key`, `store_id`, `dc_id`, `product_id`, `promo_id` |
| `dim_date` | Dimension | Calendar day (Oct 2024 to Sep 2026) | 730 | 18 | `date_key`; `event_id` to events |
| `dim_store` | Dimension | Store | 30 | 13 | `store_id` |
| `dim_dc` | Dimension | Distribution centre | 3 | 9 | `dc_id` |
| `dim_product` | Dimension | Product (SKU) | 121 | 15 | `product_id`; `supplier_id` to suppliers |
| `dim_supplier` | Dimension (via product) | Supplier | 21 | 11 | `supplier_id` |
| `dim_promotion` | Dimension | Promotion (each covers one product) | 1,528 | 10 | `promo_id` |
| `dim_event` | Dimension (via date) | Disruption event | 6 | 13 | `event_id` |
| `bridge_event_supplier` | Bridge (via event) | Event × affected supplier | 11 | 2 | `event_id` |
| `vw_current_stock_position` | Island | Store × product at the latest date | 2,991 | 25 | none |
| `fact_weather_day` | Island | Region × day | 2,190 | 6 | none |

### The fact table

`fact_source` says what each row is:

| `fact_source` | Rows describe | Key measures held | Keys populated |
|---|---|---|---|
| Store | A store's day for one product | sales, demand, lost sales, stock, waste, `oos_flag`, `store_open_flag` | `date_key`, `store_id`, `dc_id`, `product_id`, `promo_id` (when on promotion) |
| DC | A DC's day for one product | received, dispatched, store orders, DC stock and waste | `date_key`, `dc_id`, `product_id` |
| Purchase Order | One supplier order line, dated by **promised** delivery date | quantities ordered and received, delay, `on_time_flag`, `in_full_flag`, `otif_flag`, `po_status` | `date_key`, `dc_id`, `product_id` |

Measures ignore rows where their fields are null, so a store measure such as `Sum(sales_value)` automatically uses only store rows. Columns from the other row types are empty there.

The fact table also carries each store's own `max_temp_c` and `temp_anomaly_c`, so temperature can be analysed without the weather table.

## Relationships

| Name | From | To | Notes |
|---|---|---|---|
| `date_key` | `vw_fact_supply_chain` | `dim_date` | Purchase-order rows use the promised delivery date |
| `store_id` | `vw_fact_supply_chain` | `dim_store` | Empty on DC and purchase-order rows |
| `dc_id` | `vw_fact_supply_chain` | `dim_dc` | Populated on every row type |
| `product_id` | `vw_fact_supply_chain` | `dim_product` | |
| `promo_id` | `vw_fact_supply_chain` | `dim_promotion` | Only store rows on promotion have a value |
| `supplier_id` | `dim_product` | `dim_supplier` | Each product has one supplier |
| `event_id` | `dim_date` | `dim_event` | Tags each date with the disruption active that day |
| `event_id` | `bridge_event_supplier` | `dim_event` | Suppliers affected by each event |

All relationships are single-field, with cardinality left as `UNDEFINED`.

## Fields kept from linking (qualified)

These fields share a name with a key but would create a second route between tables, so they are qualified.

| Field | Qualified as | Why |
|---|---|---|
| `dim_store.dc_id` | `dim_store.dc_id` | The fact table already gives each row its DC; store → DC → fact would be a loop |
| `dim_promotion.product_id` | `dim_promotion.product_id` | Promotions join on `promo_id`; linking on product credits a product's sales to every promotion it has had |
| `bridge_event_supplier.supplier_id` | `bridge_event_supplier.supplier_id` | Suppliers already join through products |
| All keys in `vw_current_stock_position` | `vw_current_stock_position.*` | Island: the what-if snapshot must not respond to date or store selections |
| `fact_weather_day.date_key` | `fact_weather_day.date_key` | Weather needs date **and** region to join, which one key can't do |

Other descriptive fields that appear in several tables (for example `store_name`, `region`, `category`, `unit_price`) are also qualified with their table name, so dimensions refer to them as `[dim_store.store_name]` and so on.

## Islands

**`vw_current_stock_position`** is the latest stock position for every store and product, with 28-day demand and days of cover. It drives the what-if measures. Because a data product has no variables, those measures are fixed to the planned Midlands DC upgrade (3 days without dispatch). The app's supplier-outage what-if is not included, because it needs a stock-cover field the app's load script calculates.

**`fact_weather_day`** holds the Met Office-style daily maximum temperature and anomaly per region. It is kept for reference; use the fact table's `max_temp_c` for analysis.

## Master items

Master items use each field's effective name in this data product (raw names such as `oos_flag`, or qualified names such as `[dim_store.store_name]`). Synonyms are included in each item's description as "Also known as: …". Percentages use `0.0%`; the data product rejects multi-section formats such as `+0.0%;-0.0%`.

### Measures

#### Sales and availability

| Measure | Expression | Format |
|---|---|---|
| Sales | `Sum(sales_value)` | `£#,##0` |
| Units Sold | `Sum(units_sold)` | `#,##0` |
| Customer Demand Units | `Sum(demand_units)` | `#,##0` |
| Forecast Units | `Sum(forecast_units)` | `#,##0` |
| Lost Sales | `Sum(lost_sales_value)` | `£#,##0` |
| Lost Units | `Sum(lost_units)` | `#,##0` |
| Lost Sales % | `Sum(lost_sales_value) / (Sum(sales_value) + Sum(lost_sales_value))` | `0.0%` |
| Availability % | `1 - Sum(oos_flag) / Sum(store_open_flag)` | `0.0%` |
| Stockout Rate % | `Sum(oos_flag) / Sum(store_open_flag)` | `0.0%` |
| Stockout Days | `Sum(oos_flag)` | `#,##0` |
| Gross Margin | `Sum(sales_value) - Sum(cost_of_sales)` | `£#,##0` |
| Gross Margin % | `(Sum(sales_value) - Sum(cost_of_sales)) / Sum(sales_value)` | `0.0%` |
| Forecast Accuracy % | `1 - Sum(Fabs(forecast_units - demand_units)) / Sum(demand_units)` | `0.0%` |
| Forecast Bias % | `Sum(forecast_units) / Sum(demand_units) - 1` | `0.0%` |
| Promo Sales | `Sum({<on_promo_flag={1}>} sales_value)` | `£#,##0` |
| Promo Sales Share % | `Sum({<on_promo_flag={1}>} sales_value) / Sum(sales_value)` | `0.0%` |
| Average Max Temperature | `Avg([vw_fact_supply_chain.max_temp_c])` | `0.0` |
| Stores | `Count(DISTINCT [dim_store.store_name])` | `#,##0` |
| Products | `Count(DISTINCT [dim_product.product_name])` | `#,##0` |

#### Waste

| Measure | Expression | Format |
|---|---|---|
| Store Waste | `Sum(store_waste_cost)` | `£#,##0` |
| DC Waste | `Sum(dc_waste_cost)` | `£#,##0` |
| Total Waste | `Sum(store_waste_cost) + Sum(dc_waste_cost)` | `£#,##0` |
| Waste % of Sales | `(Sum(store_waste_cost) + Sum(dc_waste_cost)) / Sum(sales_value)` | `0.0%` |

#### Stock and DC

| Measure | Expression | Format |
|---|---|---|
| Store Stock (latest day) | `Sum({<date_key={"$(=Date(Max({<fact_source={'Store'}>} date_key)))"}>} store_closing_stock)` | `#,##0` |
| DC Stock (latest day) | `Sum({<date_key={"$(=Date(Max({<fact_source={'Store'}>} date_key)))"}>} dc_closing_stock)` | `#,##0` |
| Average Store Stock | `Sum(store_closing_stock) / Count(DISTINCT {<fact_source={'Store'}>} date_key)` | `#,##0` |
| Store Days of Cover | `Sum(store_closing_stock) / Sum(units_sold)` | `0.0` |
| DC Days of Cover | `Sum(dc_closing_stock) / Sum(dc_dispatched_units)` | `0.0` |
| DC Fill Rate to Stores % | `Sum(dc_dispatched_units) / Sum(dc_store_order_units)` | `0.0%` |
| DC Received Units | `Sum(dc_received_units)` | `#,##0` |
| DC Dispatched Units | `Sum(dc_dispatched_units)` | `#,##0` |

#### Supplier and purchase orders

| Measure | Expression | Format |
|---|---|---|
| Supplier OTIF % | `Sum(otif_flag) / Count(otif_flag)` | `0.0%` |
| Supplier On Time % | `Sum(on_time_flag) / Count(on_time_flag)` | `0.0%` |
| Supplier In Full % | `Sum(in_full_flag) / Count(in_full_flag)` | `0.0%` |
| Supplier Case Fill % | `Sum(po_qty_received) / Sum({<po_status-={'Open'}>} po_qty_ordered)` | `0.0%` |
| OTIF Target | `Avg(contracted_otif_pct) / 100` | `0.0%` |
| OTIF Gap to Target | `Sum(otif_flag) / Count(otif_flag) - Avg(contracted_otif_pct) / 100` | `0.0%` |
| Average Delivery Delay Days | `Avg(po_delay_days)` | `0.00` |
| PO Lines | `Sum(po_line_count)` | `#,##0` |
| Late PO Lines | `Count({<on_time_flag={0}>} po_number)` | `#,##0` |
| Failed PO Lines | `Count({<po_status={'Cancelled by supplier','Rejected - DC closed'}>} po_number)` | `#,##0` |
| Overdue Open PO Lines | `Count({<po_status={'Open'}, po_promised_date={"<=$(=Date(Max({<fact_source={'Store'}>} date_key)))"}>} po_number)` | `#,##0` |

#### What-if (fixed scenario)

| Measure | Expression | Format |
|---|---|---|
| What-if: Stores at Risk (Midlands DC, 3 days) | `Count(DISTINCT {<dc_name={'Midlands DC'}, store_days_cover={"<3"}>} [vw_current_stock_position.store_name])` | `#,##0` |
| What-if: Lines at Risk (Midlands DC, 3 days) | `Count({<dc_name={'Midlands DC'}, store_days_cover={"<3"}>} [vw_current_stock_position.product_name])` | `#,##0` |
| What-if: Lost Sales (Midlands DC, 3 days) | `Sum({<dc_name={'Midlands DC'}>} RangeMax(0, 3 - store_days_cover) * avg_daily_demand_28d * [vw_current_stock_position.unit_price])` | `£#,##0` |
| What-if: First Stockout Day (Midlands DC) | `Floor(Min({<dc_name={'Midlands DC'}>} store_days_cover)) + 1` | `0` |

### Dimensions

| Dimension | Expression | Source table |
|---|---|---|
| Date | `date_key` | dim_date (shared key) |
| Week Starting | `Date(week_start_date)` | dim_date |
| Year Month | `Date(MonthStart(date_key), 'MMM YYYY')` | dim_date |
| Year Quarter | `year_quarter` | dim_date |
| Year | `year` | dim_date |
| Day of Week | `Dual(day_name, day_of_week_num)` | dim_date |
| Season | `season` | dim_date |
| Store | `[dim_store.store_name]` | dim_store |
| Store Format | `[dim_store.store_format]` | dim_store |
| Region | `[dim_store.region]` | dim_store |
| Store Location | `GeoMakePoint([dim_store.latitude], [dim_store.longitude])` | dim_store |
| DC | `[dim_dc.dc_name]` | dim_dc |
| Category | `[dim_product.category]` | dim_product |
| Subcategory | `[dim_product.subcategory]` | dim_product |
| Product | `[dim_product.product_name]` | dim_product |
| Product Line | `product_line` | dim_product |
| Pack Type | `pack_type` | dim_product |
| Supplier | `[dim_supplier.supplier_name]` | dim_supplier |
| Supplier Country | `country` | dim_supplier |
| Sourcing | `If([dim_product.is_imported] = 1, 'Imported', 'UK sourced')` | dim_product |
| Disruption Event | `event_name` | dim_event |
| Event Type | `event_type` | dim_event |
| Promotion | `promo_name` | dim_promotion |
| Promo Uplift In Forecast | `If(uplift_in_forecast = 1, 'Yes', 'No')` | dim_promotion |
| PO Status | `po_status` | vw_fact_supply_chain |
| Holiday | `If(Len(holiday_name) > 0, holiday_name)` | dim_date |

## Checking the numbers

With the default seed, these should match the Supply Chain Retail - Demo App:

| Measure | Selection | Expected |
|---|---|---|
| Sales | Oct 2025 to Sep 2026 | £78.3m |
| Availability % | Oct 2025 to Sep 2026 | 94.6% |
| Lost Sales | Oct 2025 to Sep 2026 | £1.58m |
| Availability % by Store Format | Oct 2025 to Sep 2026 | Express 89.6%, Metro 95.0%, Large 96.4% |
| What-if: Lines at Risk (Midlands DC, 3 days) | none | 962 |
| What-if: Lost Sales (Midlands DC, 3 days) | none | about £112,530 |

## Changing the model

- **Adding or changing a relationship renames its key fields** (they take the relationship's name). Re-check any measure or dimension that names those fields afterwards, because the data product does not update expressions automatically.
- Keep to one key per join. If a new table shares more than one field name with an existing table, qualify all but the intended key.
- Qlik's automatic suggestions match on field names only. Review them against the rules above before accepting them.
