"""Writes master_items.json and master_items.csv (measures + dimensions with descriptions and synonyms)."""
import json, csv, os, sys
HERE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
MAXD = "{<Date={\"$(=Date(Max({<[Fact Source]={'Store'}>} Date)))\"}>}"   # latest STORE date (open POs can be dated later)

M = [
 # name, expression, description, number format, synonyms
 ("Sales", "Sum([Sales Value])", "Store revenue in GBP after promotional discounts.", "£#,##0", "revenue, turnover, takings, sales value, sales £"),
 ("Units Sold", "Sum([Units Sold])", "Units sold to customers in stores.", "#,##0", "volume, units, quantity sold, sales units"),
 ("Customer Demand Units", "Sum([Demand Units])", "Estimated customer demand in units, including demand that could not be met because the shelf was empty.", "#,##0", "demand, true demand, unconstrained demand"),
 ("Forecast Units", "Sum([Forecast Units])", "Units forecast by the replenishment system and used to place store orders.", "#,##0", "forecast, planned units, predicted sales"),
 ("Lost Sales", "Sum([Lost Sales Value])", "Revenue lost because products were out of stock (unmet demand x selling price).", "£#,##0", "missed sales, lost revenue, stockout cost, unmet demand value, sales lost to stockouts"),
 ("Lost Units", "Sum([Lost Units])", "Units of customer demand that could not be met because the shelf was empty.", "#,##0", "unmet demand, missed units"),
 ("Lost Sales %", "Sum([Lost Sales Value]) / (Sum([Sales Value]) + Sum([Lost Sales Value]))", "Share of potential revenue lost to stockouts.", "0.0%", "lost sales rate, sales loss %"),
 ("Availability %", "1 - Sum([OOS Flag]) / Sum([Store Open Flag])", "On-shelf availability: share of open store-product-days with no stockout. 100% means never out of stock.", "0.0%", "on-shelf availability, OSA, in-stock rate, product availability, availability rate"),
 ("Stockout Rate %", "Sum([OOS Flag]) / Sum([Store Open Flag])", "Share of open store-product-days where the product ran out (lost sales or zero closing stock).", "0.0%", "out of stock rate, OOS rate, stock-out rate, empty shelf rate, gaps"),
 ("Stockout Days", "Sum([OOS Flag])", "Number of store-product-days with a stockout.", "#,##0", "out of stock days, OOS days, stockouts, number of stockouts, gaps"),
 ("Store Waste", "Sum([Store Waste Cost])", "Value at cost of stock written off in stores (expired or damaged).", "£#,##0", "store shrink, wastage, write-offs in store, spoilage"),
 ("DC Waste", "Sum([DC Waste Cost])", "Value at cost of stock written off at distribution centres (too old to send to stores).", "£#,##0", "warehouse waste, depot waste, DC write-offs"),
 ("Total Waste", "Sum([Store Waste Cost]) + Sum([DC Waste Cost])", "Total waste at cost across stores and DCs.", "£#,##0", "waste, wastage, shrink, spoilage, write-offs"),
 ("Waste % of Sales", "(Sum([Store Waste Cost]) + Sum([DC Waste Cost])) / Sum([Sales Value])", "Total waste at cost as a share of sales.", "0.0%", "waste rate, wastage %, shrink %"),
 ("Gross Margin", "Sum([Sales Value]) - Sum([Cost of Sales])", "Sales minus cost of goods sold (before waste).", "£#,##0", "margin, profit, GM"),
 ("Gross Margin %", "(Sum([Sales Value]) - Sum([Cost of Sales])) / Sum([Sales Value])", "Gross margin as a share of sales.", "0.0%", "margin %, GM %"),
 ("Forecast Accuracy %", "1 - Sum(Fabs([Forecast Units] - [Demand Units])) / Sum([Demand Units])", "1 minus weighted absolute percentage error of the forecast against customer demand.", "0.0%", "forecast accuracy, WAPE, forecast error"),
 ("Forecast Bias %", "Sum([Forecast Units]) / Sum([Demand Units]) - 1", "Positive = over-forecasting, negative = under-forecasting versus customer demand.", "0.0%", "forecast bias, under-forecast, over-forecast"),
 ("Store Stock (latest day)", f"Sum({MAXD} [Store Closing Stock])", "Store closing stock in units on the latest date in the current selection.", "#,##0", "store inventory, stock on hand, store stock level, inventory"),
 ("DC Stock (latest day)", f"Sum({MAXD} [DC Closing Stock])", "DC closing stock in units on the latest date in the current selection.", "#,##0", "warehouse stock, depot inventory, DC inventory"),
 ("Average Store Stock", "Sum([Store Closing Stock]) / Count(DISTINCT {<[Fact Source]={'Store'}>} Date)", "Average daily store closing stock in units over the selected period.", "#,##0", "average inventory, avg stock"),
 ("Store Days of Cover", "Sum([Store Closing Stock]) / Sum([Units Sold])", "Average store stock divided by average daily sales: how many days current store stock would last.", "0.0", "days cover, store cover, days of stock, weeks cover"),
 ("DC Days of Cover", "Sum([DC Closing Stock]) / Sum([DC Dispatched Units])", "Average DC stock divided by average daily dispatches to stores.", "0.0", "warehouse cover, DC cover, depot days of stock"),
 ("DC Fill Rate to Stores %", "Sum([DC Dispatched Units]) / Sum([DC Store Order Units])", "Share of store order units that the DC was able to dispatch.", "0.0%", "DC service level, store fill rate, warehouse fill rate, depot service level"),
 ("DC Received Units", "Sum([DC Received Units])", "Units received at DCs from suppliers.", "#,##0", "goods received, inbound units, receipts"),
 ("DC Dispatched Units", "Sum([DC Dispatched Units])", "Units shipped from DCs to stores.", "#,##0", "outbound units, shipments to stores, despatches"),
 ("Supplier OTIF %", "Sum([OTIF Flag]) / Count([OTIF Flag])", "Share of supplier purchase order lines delivered on time AND in full (by promised delivery date).", "0.0%", "on time in full, OTIF, supplier service level, supplier performance, delivery performance"),
 ("Supplier On Time %", "Sum([On Time Flag]) / Count([On Time Flag])", "Share of purchase order lines delivered on or before the promised date.", "0.0%", "on-time delivery, punctuality, OTD"),
 ("Supplier In Full %", "Sum([In Full Flag]) / Count([In Full Flag])", "Share of purchase order lines delivered with the full quantity.", "0.0%", "in full rate, complete deliveries"),
 ("Supplier Case Fill %", "Sum([PO Qty Received]) / Sum({<[PO Status]-={'Open'}>} [PO Qty Ordered])", "Units received as a share of units ordered from suppliers (excluding open orders).", "0.0%", "supplier fill rate, case fill, unit fill rate"),
 ("OTIF Target", "Avg([Contracted OTIF Target])", "Contracted supplier OTIF target.", "0.0%", "OTIF SLA, contracted service level"),
 ("OTIF Gap to Target", "Sum([OTIF Flag]) / Count([OTIF Flag]) - Avg([Contracted OTIF Target])", "Supplier OTIF minus contracted target, in percentage points. Negative = below target.", "+0.0%;-0.0%", "OTIF shortfall, SLA gap"),
 ("Average Delivery Delay Days", "Avg([PO Delay Days])", "Average days late versus promised delivery date for delivered purchase order lines.", "0.00", "average delay, lateness, days late"),
 ("PO Lines", "Sum([PO Line Count])", "Number of supplier purchase order lines.", "#,##0", "purchase orders, order lines, deliveries"),
 ("Late PO Lines", "Count({<[On Time Flag]={0}>} [PO Number])", "Purchase order lines not delivered on the promised date (includes cancelled and rejected loads).", "#,##0", "late deliveries, late orders"),
 ("Failed PO Lines", "Count({<[PO Status]={'Cancelled by supplier','Rejected - DC closed'}>} [PO Number])", "Purchase order lines cancelled by the supplier or turned away by a closed DC.", "#,##0", "cancelled loads, rejected deliveries, failed deliveries"),
 ("Overdue Open PO Lines", "Count({<[PO Status]={'Open'}, [PO Promised Date]={\"<=$(=Date(Max({<[Fact Source]={'Store'}>} Date)))\"}>} [PO Number])", "Open purchase order lines already past their promised delivery date.", "#,##0", "overdue orders, outstanding late orders"),
 ("Promo Sales", "Sum({<[On Promo Flag]={1}>} [Sales Value])", "Sales of products while on promotion.", "£#,##0", "promotional sales, deal sales"),
 ("Promo Sales Share %", "Sum({<[On Promo Flag]={1}>} [Sales Value]) / Sum([Sales Value])", "Share of sales made on promotion.", "0.0%", "promo participation, promotional mix"),
 ("Average Max Temperature", "Avg([Max Temp C])", "Average daily maximum temperature (C) in the store regions selected.", "0.0", "temperature, weather, heat"),
 ("Stores", "Count(DISTINCT StoreID)", "Number of stores.", "#,##0", "store count"),
 ("Products", "Count(DISTINCT ProductID)", "Number of products.", "#,##0", "SKU count, product count, lines"),
 # what-if (island table)
 ("What-if: Stores at Risk (DC outage)", "Count(DISTINCT {<[Position DC]={'$(vWI_DC)'}, [Position Store Days Cover]={\"<$(vWI_Days)\"}>} [Position Store])",
  "Stores that would run out of at least one product if the chosen DC stopped dispatching for the chosen number of days.", "#,##0", "what if DC down, DC outage impact, stores affected"),
 ("What-if: Products at Risk (DC outage)", "Count({<[Position DC]={'$(vWI_DC)'}, [Position Store Days Cover]={\"<$(vWI_Days)\"}>} [Position Product])",
  "Store-product combinations that would stock out during the DC outage.", "#,##0", "store-products at risk, lines at risk"),
 ("What-if: Lost Sales (DC outage)", "Sum({<[Position DC]={'$(vWI_DC)'}>} RangeMax(0, $(vWI_Days) - [Position Store Days Cover]) * [Position Daily Demand] * [Position Unit Price])",
  "Projected revenue lost if the chosen DC is down for the chosen number of days, from current store stock and recent demand.", "£#,##0", "what if DC down, projected lost sales, outage cost"),
 ("What-if: Lost Sales (supplier outage)", "Sum({<[Position Supplier]={'$(vWI_Supplier)'}>} RangeMax(0, $(vWI_Days) - [Position Network Days Cover]) * [Position Daily Demand] * [Position Unit Price])",
  "Projected revenue lost if the chosen supplier stops shipping for the chosen number of days, using store plus DC stock.", "£#,##0", "what if supplier fails, supplier outage impact"),
 ("What-if: First Stockout Day", "Floor(Min({<[Position DC]={'$(vWI_DC)'}>} [Position Store Days Cover])) + 1",
  "Day of the outage on which the first product runs out (day 1 = the first day of the outage).", "0", "when do we run out, first stockout"),
]

D = [
 ("Date", "Date", "Calendar date.", "day"),
 ("Week Starting", "[Week Starting]", "Monday of the week.", "week, week commencing"),
 ("Year Month", "[Year Month]", "Calendar month.", "month"),
 ("Year Quarter", "[Year Quarter]", "Calendar quarter.", "quarter"),
 ("Year", "Year", "Calendar year.", "year"),
 ("Day of Week", "[Day of Week]", "Day of the week.", "weekday"),
 ("Season", "Season", "Winter, Spring, Summer, Autumn.", "season"),
 ("Store", "[Store Name]", "Store name.", "shop, branch, outlet"),
 ("Store Format", "[Store Format]", "Large (superstore), Metro (mid-size) or Express (convenience).", "format, store type, store size"),
 ("Region", "Region", "Store region: North, Midlands, South.", "area, geography"),
 ("Store Location", "[Store Location]", "Store map point.", "map, location"),
 ("DC", "[DC Name]", "Distribution centre that holds the stock / replenishes the store.", "distribution centre, distribution center, warehouse, depot"),
 ("Category", "Category", "Fresh Produce or Chilled Dairy.", "department"),
 ("Subcategory", "Subcategory", "e.g. Berries, Milk, Yoghurt, Salad & Leaves.", "product group, sub-category"),
 ("Product", "Product", "Product name with pack size.", "item, SKU, line"),
 ("Product Line", "[Product Line]", "Product name without pack size.", "product family"),
 ("Pack Type", "[Pack Type]", "Standard or Big Pot (large yoghurt pots).", "pack format"),
 ("Supplier", "Supplier", "Supplier name.", "vendor, grower, producer"),
 ("Supplier Country", "[Supplier Country]", "Supplier country of origin.", "origin, source country"),
 ("Sourcing", "Sourcing", "Imported or UK sourced.", "imported vs domestic"),
 ("Disruption Event", "[Event Name]", "Supply chain disruption active on the date (e.g. North DC WMS cyber incident, July 2026 heatwave).", "event, incident, disruption, outage"),
 ("Event Type", "[Event Type]", "DC outage, supplier/transport disruption, weather, promotion planning failure.", "incident type"),
 ("Promotion", "[Promotion]", "Promotion name.", "promo, deal, offer"),
 ("Promo Uplift In Forecast", "[Promo Uplift In Forecast]", "Whether the promotional uplift was loaded into the forecast.", "promo forecast"),
 ("PO Status", "[PO Status]", "Delivered, Delivered late, Delivered short, Cancelled by supplier, Rejected - DC closed, Open.", "delivery status, order status"),
 ("Holiday", "Holiday", "Bank holiday name.", "bank holiday"),
]

out = {"measures": [dict(name=n, expression=e, description=d, numberFormat=f, synonyms=[s.strip() for s in syn.split(",")])
                    for n, e, d, f, syn in M],
       "dimensions": [dict(name=n, field=f, description=d, synonyms=[s.strip() for s in syn.split(",")]) for n, f, d, syn in D]}
json.dump(out, open(os.path.join(HERE, "master_items.json"), "w"), indent=2)
with open(os.path.join(HERE, "master_items.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["type", "name", "expression_or_field", "description", "number_format", "synonyms"])
    for n, e, d, f, syn in M:
        w.writerow(["measure", n, e, d, f, syn])
    for n, f, d, syn in D:
        w.writerow(["dimension", n, f, d, "", syn])
print(len(M), "measures,", len(D), "dimensions")
