# Meadowvale Grocers - Question Bank

Expected answers are computed by SQL against the MySQL database (data to 2026-09-30). Use them to check Qlik Answers, Insight Advisor or MCP responses. "Last 12 months" = 1 Oct 2025 to 30 Sep 2026. The SQL for every data question is in question_bank.csv.

## Sales & demand

| # | Question | Expected answer |
|---|---|---|
| 1 | What were total sales in the last 12 months (Oct 2025 to Sep 2026)? | £78,275,352 |
| 2 | Which subcategory had the highest sales in the last 12 months? | Milk £12,423,979; Cheese £11,268,164; Berries £7,844,801 |
| 3 | How did berry sales in July 2026 compare with July 2025? | July 2025 £983,494 vs July 2026 £1,092,230 (+11.1%) |
| 4 | Which store had the highest sales in September 2026? | Milton Keynes Kingston £469,015; Southampton Portswood £409,460; Sheffield Meadowhall Rd £403,720 |
| 5 | What share of sales was made on promotion in the last 12 months? | 22.5% |
| 6 | What is forecast accuracy for Chilled Dairy vs Fresh Produce (last 12 months)? | Fresh Produce accuracy 73.6%, bias -1.5%; Chilled Dairy accuracy 73.6%, bias -1.2% |
| 7 | How much does milk demand per store rise on days over 28C? | 1019 units/store/day on 28C+ days vs 807 on other summer days (+26%) *(Customer demand, June to August, both summers)* |

## Availability

| # | Question | Expected answer |
|---|---|---|
| 8 | What was on-shelf availability over the last 12 months? | 94.6% |
| 9 | Which store format has the worst availability? | Express 89.6%; Metro 95.0%; Large 96.4% |
| 10 | Which 5 stores had the most stockout days in 2026 (Jan to Sep)? | London Kensington Express (2,112); Portsmouth Southsea Express (2,100); Bournemouth Square Express (2,007); Preston Station Express (1,878); Stoke Hanley Express (1,789) |
| 11 | Which stores ran out of Semi-Skimmed Milk 4 pints most often in July 2026? | Portsmouth Southsea Express (14 days); Bournemouth Square Express (11 days); Durham Market Express (8 days) |
| 12 | How much revenue was lost to stockouts in the last 12 months? | £1,575,134 (2.0% of potential sales) |

## Disruption events

| # | Question | Expected answer |
|---|---|---|
| 13 | How much revenue did we lose during the North DC outage? | £199,460 at North DC stores during the outage (17-21 Nov 2025); £300,452 including the recovery to 24 Nov *(North DC stores only)* |
| 14 | What was availability at North DC stores during the outage compared with the 4 weeks before? | 30.4% during vs 96.4% in the prior 4 weeks |
| 15 | How much stock was written off at the North DC during the outage? | £54,708 in the outage week (17-23 Nov) vs a normal week of about £7,475 |
| 16 | How many supplier deliveries were turned away during the North DC outage? | 323 PO lines worth £227,054 at cost |
| 17 | What was the case fill rate for Spanish suppliers before and during the Iberian disruption? | Case fill 98.3% in Feb 2026 vs 76.3% during the disruption; OTIF 74.8% vs 4.2% |
| 18 | Which DC was hit hardest by the Iberian freight disruption? | South DC availability 47.1%, lost £101,581; Midlands DC availability 75.7%, lost £60,618; North DC availability 78.3%, lost £39,711 *(Products from the four affected suppliers, 9 Mar to 2 Apr 2026 (includes the knock-on week))* |
| 19 | How much revenue did the Big Pot Yoghurt Fortnight lose to stockouts? | £50,235 lost vs £154,848 sold; Big Pot availability 46.6% |
| 20 | What was the forecast bias on Big Pot yoghurts during the promotion? | -41% (forecast well below demand) |
| 21 | Which subcategories saw the biggest drop in availability during the July 2026 heatwave? | Yoghurt 95.7% -> 80.1%; Berries 92.3% -> 81.9%; Cream 97.9% -> 88.3%; Salad & Leaves 95.3% -> 86.1% |
| 22 | Which region was hit hardest by the heatwave? | South lost £53,138, availability 88.1%, peak 34.8C; Midlands lost £21,378, availability 92.8%, peak 32.7C; North lost £13,655, availability 93.7%, peak 28.8C |
| 23 | Which products are affected by the Souss Valley labour shortage and how bad is it? | Raspberries 150g availability 46.7%, lost £20,335; Blackberries 150g availability 48.4%, lost £5,739; Baby Plum Tomatoes 325g availability 76.9%, lost £3,751 |

## Suppliers

| # | Question | Expected answer |
|---|---|---|
| 24 | Which supplier has the worst OTIF over the last 12 months, and what is its target? | Agro Levante S.L. 65.4% vs 95% target; Souss Valley Growers 78.7% vs 92% target; Rift Valley Fresh 84.0% vs 92% target |
| 25 | Which suppliers met their OTIF target in 2026 (Jan to Sep)? | Somerset Cheddar Co 97.5% (target 97%); Caribe Banana Ripeners 97.0% (target 96%); Kent Orchards Ltd 97.0% (target 96%); Munster Butter Co-op 95.6% (target 95%); Cornish Leaf Co 95.4% (target 95%); Fenland Fresh Produce 95.3% (target 95%); Nordic Oat Co AB 94.4% (target 93%) |
| 26 | What is Souss Valley Growers' OTIF in September 2026 compared with August? | August 78.2% vs September 56.7% (avg delay 0.19 vs 0.57 days) |
| 27 | How many purchase order lines are overdue at the end of September 2026? | 20 lines: Souss Valley Growers 9; Kent Orchards Ltd 6; Severn Vale Milk Co 5 |

## Waste & inventory

| # | Question | Expected answer |
|---|---|---|
| 28 | What is waste as a % of sales by category (last 12 months)? | Fresh Produce 3.5%; Chilled Dairy 0.3% *(Store plus DC waste at cost)* |
| 29 | Which product has the highest store waste cost (last 12 months)? | Strawberries 400g £18,319; Bananas 5 pack £13,605; Blueberries 150g £12,542 |
| 30 | How has availability of imported products at South DC stores changed since the lean safety stock policy started in January 2026? | Midlands DC 2025: 95.7%; Midlands DC 2026: 95.4%; North DC 2025: 95.7%; North DC 2026: 95.2%; South DC 2025: 95.8%; South DC 2026: 93.4% *(Jan-Sep 2025 vs Jan-Sep 2026, excluding the Iberian disruption window so the policy effect is isolated)* |
| 31 | Which products have the least store cover right now? | Blackberries 150g 0.16 days in store, 0.01 at DC; Baby Plum Tomatoes 325g 0.88 days in store, 2.17 at DC; Nectarines 4 pack 1.08 days in store, 2.29 at DC; Strawberries 400g 1.14 days in store, 2.11 at DC *(Position at close of 30 Sep 2026, including tomorrow's inbound delivery)* |

## What-if & predictive

| # | Question | Expected answer |
|---|---|---|
| 32 | If the Midlands DC is down for 3 days (the planned WMS upgrade), how many stores run out and how much revenue is at risk? | All 10 Midlands stores; 962 of 997 store-product lines run out; about £112,530 lost sales; first stockouts on day 1 *(Qlik what-if measure with vWI_DC = Midlands DC, vWI_Days = 3)* |
| 33 | If Agro Levante stopped shipping for 5 days, what would we lose? | About £12,832 of lost sales across 6 products *(Qlik what-if measure with vWI_Supplier = Agro Levante S.L., vWI_Days = 5)* |
| 34 | Which products are most at risk of stocking out next week? | Reference model (holdout AUC 0.71) ranks Raspberries 150g, Blackberries 150g, Baby Plum Tomatoes 325g highest; Express stores score 2.9x Large stores. Main drivers: store format, dc days cover, promo planned next 7d, promo planned uplift, forecast temp anomaly next 7d c. *(Reference gradient-boosting model on ml_stockout_training; exact scores will differ in Qlik Predict)* |

## Data + documents (hybrid)

| # | Question | Expected answer |
|---|---|---|
| 35 | What service credits are due from Agro Levante for the last 12 months? | About £105,336: the 5% cap applies in each of 11 months (OTIF 10+ points below the 95% target); March 2026 is excluded as force majeure (Iberian blockades) *(Needs the OTIF data plus the service-credit and force majeure terms in the Supplier Agreements Summary; credit base = received value at cost)* |

## Knowledge base only (answers are in the documents)

| # | Question | Expected answer / what good looks like | Source |
|---|---|---|---|
| 36 | What is our contingency plan if a DC goes offline? | Playbook section 3: divert inbound loads to the nearest DC instead of rejecting them; failover from the nearest DC (Midlands can cover 25% of North DC chilled and 15% of produce volume for up to 5 days); direct-to-store milk from Pennine Dairies and Severn Vale Milk for Level 3 outages; for planned downtime, build 1.5 days of store cover on long-life lines. | KB06 |
| 37 | What were the root causes of the Big Pot yoghurt stockouts? | The promotion's uplift was never loaded into the forecast (left at 1.0 after the forecast lock); the promotion was agreed inside Attica Yoghurt's 6-day lead time; no low-cover alert for promoted lines. | KB03 |
| 38 | Why did South DC cut its safety stock? | The South DC Inventory Reduction Programme (from 5 Jan 2026) cut safety stock from 2.0 to 0.5 days to reduce working capital and DC waste, as a 12-month trial. A proposal to restore 1.5 days on imported lines is due for decision in October 2026. | KB07, KB02 |
| 39 | Can we claim service credits from Souss Valley for September? | Yes. Labour shortages are not force majeure, so credits apply from 18 September: 0.5% of the month's invoice per point below the 92% target, capped at 5%. September OTIF was 56.7%, so the 5% cap applies. | KB05, KB08 |
| 40 | What triggers the heat protocol and what does it do? | A Met Office forecast of 28C or more for 2+ consecutive days in a region. Forecast uplifts: milk +25%, yoghurt +40%, cream +30%, salad +30%, berries and stone fruit +20%; 72 hours' notice to dairy suppliers; Express stores prioritised for top-ups. | KB06 |
| 41 | Who do I escalate a dairy supplier failure to? | Gareth Pryce, Supplier Relationship Manager, Dairy. Level 3 incidents are declared by Helen Marsh, Head of Supply Chain. | KB06 |
| 42 | What is the alternate source if Agro Levante cannot supply? | Westland Glasshouse for tomatoes and peppers (year round); Cornish Leaf Co for lettuce (May to October). | KB06 |

## Data + documents (hybrid) - more

| # | Question | Expected answer / what good looks like | Source |
|---|---|---|---|
| 43 | Is Agro Levante meeting its contract, and what happens next? | No. OTIF is 65.4% over the last 12 months against a 95% target, below target in 12 of 12 months. It has been on an improvement plan since April 2026; lettuce and peppers go to re-tender if OTIF has not reached 85% by October 2026. | Data + KB08 |
| 44 | How does the planned Midlands DC cut-over risk compare with the North DC cyber incident? | Unmitigated, a 3-day Midlands outage is projected at about £112,530 lost sales across 10 of 10 stores; the unplanned 5-day North DC outage cost £199,460 during the outage and £300,452 including recovery. | Data (what-if) + KB01, KB09 |
| 45 | Is the South DC lean safety stock trial working? | Open question for analysis. Data: imported-product availability in South DC stores went from 95.8% to 93.4%; Iberian disruption availability by DC: South DC 47.1%; Midlands DC 75.7%; North DC 78.3%; Big Pot promotion worst DC: South DC (36.5%). Documents: the trial aimed to cut working capital and DC waste; decision due October 2026. A good answer weighs lost sales against the inventory saving. | Data + KB02, KB07 |

## Agentic prompts for Claude via the Qlik MCP server

| # | Question | Expected answer / what good looks like | Source |
|---|---|---|---|
| 46 | Prepare a briefing for the Midlands DC cut-over: size the risk, list the store-product lines that run out first, and recommend which mitigation options to approve. | Uses vw_current_stock_position / the what-if measures, plus KB09 and KB06. |  |
| 47 | Build a supplier scorecard for the quarterly review with Agro Levante, including service credits owed. | OTIF, case fill and delay trend by month; credits per the Supplier Agreements Summary (March 2026 excluded): about £105,336. |  |
| 48 | Investigate why availability in South DC stores fell in 2026 and write a one-page recommendation on the lean safety stock trial. | Should find the 5 Jan 2026 policy change, the event exposure, and the decision due in October. |  |
| 49 | Using this week's stockout risk scores, draft the produce team's exceptions list with recommended actions. | Should lead with the Souss Valley lines and use the alternate sources in the Playbook. |  |
| 50 | If the heat protocol uplifts had applied in July 2026, roughly how much of the heatwave lost sales might we have avoided? | Combines heatwave lost sales by subcategory with the protocol's uplift percentages; note dairy supplier surge capacity is a constraint. |  |
| 51 | Create a sheet in the supply chain app showing weekly availability by DC with the disruption events highlighted. | Exercises the MCP create-sheet / add-chart tools against the app. |  |
