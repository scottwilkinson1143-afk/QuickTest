# Qlik Cloud setup: Meadowvale supply chain demo

## 1. Data connection

1. In the space where the app will live, create a data connection with the **MySQL** connector, pointing at the server that holds `meadowvale_supply_chain`.
2. Name it **MySQL_Meadowvale**. If you use another name, change the `LIB CONNECT TO` line in `load_script_mysql.qvs`; in a shared space it reads `'SpaceName:MySQL_Meadowvale'`.
3. Qlik Cloud has to reach the server: use a public endpoint with Qlik Cloud's IP addresses allow-listed, or a Qlik Data Gateway (Direct Access) for a server on your network.

## 2. App

1. Create an app and paste the load script for your option into the data load editor: `load_script_mysql.qvs` for the SQL option, or `load_script_files.qvs` for the files-only option (the `///$tab` lines become separate tabs).
2. Reload. It loads about 2.6 million fact rows and takes a minute or two.

### Data model

- **Facts** is one concatenated table, with `[Fact Source]` = Store, DC or Purchase Order. Store measures (`[Sales Value]`, `[OOS Flag]` and so on), DC measures (`[DC ...]`) and PO measures (`[PO ...]`, `[OTIF Flag]`) sit on their own rows, so master measures need no set analysis to separate them.
- **Shared keys:** Date, StoreID, DCID and ProductID. Purchase order rows are dated by the **promised** delivery date, which is the OTIF convention.
- **Dimension tables:** Calendar (linked to Events through EventID), Stores, DCs, Products (linked to Suppliers) and Promotions.
- **`[Stock Position]`** is an unlinked (island) table holding the latest stock position. It is used only by the what-if measures.

## 3. Master items

`master_items.csv` / `.json` define 47 measures and 26 dimensions. Each has a business description and synonyms, and these are what make Qlik Answers and Insight Advisor understand questions like "what was OSA in Express stores during the heatwave".

You can create them in two ways:

- **By hand:** create each one in Master items, paste the description, and add the synonyms as tags.
- **Through the Qlik MCP server:** ask Claude to "create the master measures and dimensions in master_items.json in the Meadowvale app", and it will use the create-measure and create-dimension tools.

Then, in **Business logic > Vocabulary**, add the synonyms for the key terms. The most important ones:

| Term | Synonyms to add |
|---|---|
| Availability % | OSA, on-shelf availability, in-stock rate |
| Stockout | OOS, out of stock, gap, empty shelf |
| DC | warehouse, depot, distribution centre |
| Lost Sales | missed sales, unmet demand |
| Supplier OTIF % | on time in full, supplier service level |

Also in Business logic, set **Date** as the default calendar period field. Mark **Lost Sales**, **Total Waste** and **Stockout Rate %** as "lower is better".

## 4. Suggested sheets

1. **Overview:** KPIs (Sales, Availability %, Lost Sales, Total Waste, Supplier OTIF %); weekly availability line by DC; map of stores coloured by availability.
2. **Availability:** store format x subcategory heatmap; worst 20 store-products; lost sales by event.
3. **Suppliers:** OTIF % vs OTIF Target by supplier; monthly OTIF trend; PO status mix.
4. **Events:** filter on Disruption Event; before/during comparison of availability and lost sales by DC.
5. **What-if:** see section 5.

## 5. What-if outage sheet

The script creates three variables:

- `vWI_DC`: the DC that goes down. Must be an exact DC Name: North DC, Midlands DC or South DC.
- `vWI_Supplier`: the supplier that stops shipping. Must be an exact Supplier name.
- `vWI_Days`: length of the outage in days.

Build the sheet as follows:

1. Add a **variable input** object for each variable: a dropdown for the DC, a dropdown for the supplier, and a 1 to 7 slider for the days.
2. Add **KPIs** using the master measures:
   - What-if: Stores at Risk (DC outage)
   - What-if: Lost Sales (DC outage)
   - What-if: First Stockout Day
   - What-if: Lost Sales (supplier outage)
3. Add a **table** on `[Position Store]` and `[Position Product]`, with these columns: `[Position Store Days Cover]`, `[Position Daily Demand]`, and the projected lost sales expression from the DC-outage measure. Sort by cover, ascending.

The headline case is Midlands DC for 3 days. It should show 10 stores at risk, about £112,530 of lost sales, and first stockouts on day 1. This matches the draft cut-over plan in the knowledge base.

## 6. Qlik Answers

1. Create a **knowledge base** and upload the nine PDFs in `knowledge_base/`. They include incident reports, a promotion review, the contingency playbook, the inventory policy, supplier agreements and the draft Midlands cut-over plan. Their figures match the data.
2. Create an **assistant** that uses the knowledge base. Where your tenant supports structured sources, also connect the app, so one assistant can answer both "what happened" (data) and "what's our policy" (documents).
3. Test it with `question_bank.md`. It has data questions with expected answers, document-only questions, and hybrid questions such as Agro Levante service credits, which need the OTIF data and the contract terms together.

## 7. MCP / agentic

With the Qlik MCP server connected to Claude or another agent, use the "Agentic prompts" section of the question bank. These are multi-step tasks, such as a cut-over briefing, a supplier QBR scorecard or a lean-policy recommendation, that combine app queries with the knowledge base.

The MySQL helper views give an agent with database access an easy entry point. The most useful is `vw_current_stock_position`, which holds the latest stock and cover for every store-product.

## 8. Qlik Predict: next-week stockout risk

1. Make `ml_stockout_training` available as a dataset: either load it from the MySQL connection into a data file, or upload `data/ml_stockout_training.csv` from the output folder.
2. Create an ML experiment.
   - **Target:** `stockout_next_7d` (Yes / No; about 25.3% Yes).
   - **Exclude** `row_id`, `snapshot_date`, `store_id`, `product_id` and **`oos_days_next_7d`**. That last column is the outcome itself, so leaving it in leaks the answer.
3. Train with the defaults. A reference gradient-boosting model reaches an AUC of about 0.71 on a time-based holdout (April to September 2026). Its main drivers: store format, dc days cover, promo planned next 7d, promo planned uplift, forecast temp anomaly next 7d c, subcategory, supplier id.
4. Deploy the best model and score `ml_stockout_scoring` (the 28 Sep 2026 snapshot). Expect Raspberries 150g, Blackberries 150g, Baby Plum Tomatoes 325g to score highest, and Express stores about 2.9 times higher than Large stores.
5. Load the predictions back into the app keyed on `row_id`, or on store and product, to build a "next week's risks" sheet.
