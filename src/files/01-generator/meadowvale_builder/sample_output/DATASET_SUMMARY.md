# Meadowvale Grocers - dataset summary

Built 27 Oct 2026 08:50 with seed 20261022, loaded into `meadowvale_supply_chain` on 127.0.0.1 (MySQL 8.0.46-0ubuntu0.24.04.4). Data to 2026-09-30.

## Headline (last 12 months)

- Sales £78,275,352; availability 94.6%; lost sales £1,575,134 (2.0% of potential sales)
- Availability by format: Express 89.6%; Metro 95.0%; Large 96.4%
- Waste % of sales: Fresh Produce 3.5%; Chilled Dairy 0.3%
- Lowest supplier OTIF: Agro Levante S.L. 65.4% vs 95%; Souss Valley Growers 78.7% vs 92%; Rift Valley Fresh 84.0% vs 92%
- South DC lean policy: imported availability 95.8% (2025) to 93.4% (2026, Jan-Sep)

## Events

| Event | When | What the data shows |
|---|---|---|
| North DC WMS cyber incident | 17-21 Nov 2025 | North availability 96.4% to 30.4%; £199,460 lost (£300,452 with recovery); £54,708 DC write-offs; 323 supplier lines turned away |
| Iberian freight disruption | 9-29 Mar 2026 | Spanish case fill 98.3% to 76.3%; availability by DC: South DC 47.1%; Midlands DC 75.7%; North DC 78.3% |
| Big Pot Yoghurt Fortnight | 4-17 May 2026 | availability 46.6%; £50,235 lost; forecast 41% below demand |
| July 2026 heatwave | 13-22 Jul 2026 | lost sales by region: South £53,138; Midlands £21,378; North £13,655 |
| Souss Valley labour shortage | 18 Sep 2026, ongoing | Raspberries 150g 46.7%; Blackberries 150g 48.4%; Baby Plum Tomatoes 325g 76.9% |
| Midlands DC WMS upgrade (what-if) | 12-14 Oct 2026, planned | 10/10 stores at risk; about £112,530 lost over 3 days |

## Storyline checks

- PASS: North DC outage drops North availability below 50%
- PASS: Other DCs unaffected by the North DC outage (availability above 93%)
- PASS: Iberian disruption hits South DC hardest
- PASS: South DC imported availability falls after the lean policy more than other DCs
- PASS: Big Pot promotion availability below 60%
- PASS: Big Pot forecast under demand by more than 25%
- PASS: Heatwave lost sales highest in the South
- PASS: Souss Valley raspberries or blackberries below 60% availability
- PASS: Express stores have the lowest availability
- PASS: Agro Levante has the worst supplier OTIF
- PASS: Agro Levante below target every month
- PASS: Midlands DC 3-day what-if puts every Midlands store at risk

## Reference stockout model

Holdout AUC 0.71. Top risks for the scoring week: Raspberries 150g (0.99); Blackberries 150g (0.99); Baby Plum Tomatoes 325g (0.80); Mature Cheddar 400g (0.38); Semi-Skimmed Milk 4 pints (0.36). Express stores score 2.9x Large stores. Drivers: store format, dc days cover, promo planned next 7d, promo planned uplift, forecast temp anomaly next 7d c, subcategory, supplier id.
