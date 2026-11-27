"""Knowledge-base documents for Qlik Answers, written from live figures (see figures.py),
rendered to Markdown and PDF (pure Python, ReportLab)."""
import os, re
from . import catalogue as C


# ------------------------------------------------------------------ formatting helpers
def gbp(v): return f"£{v:,.0f}"
def pct(v): return f"{100 * v:.1f}%"
def chg(v): return f"{100 * v:+.0f}%"
def dlong(d): return f"{d.day} {d.strftime('%b')}"
def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)
def join_and(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
def check(F, text_start):
    return next((ok for desc, ok in F["checks"] if desc.startswith(text_start)), False)


# ------------------------------------------------------------------ documents
def kb01(F):
    daily = F["ev01_daily"]
    prof = "; ".join(f"{dlong(d)} {pct(a)}" for d, a in daily)
    return f"""---
title: "Incident Report: North DC WMS Cyber Incident"
subtitle: "Meadowvale Grocers - Supply Chain Incident Review IR-2025-014"
date: "Final version, 15 December 2025"
---

| | |
|---|---|
| **Incident window** | 17 to 21 November 2025 (dispatch fully restored 24 November) |
| **Site** | North DC, Doncaster (DC01) |
| **Stores affected** | 10 stores replenished by North DC: {join_and(s[1] for s in C.STORES if s[4] == 'DC01')} |
| **Severity** | Critical (Level 3 DC outage under the Contingency Playbook) |
| **Incident owner** | Craig Holloway, General Manager, North DC |
| **Review chair** | Helen Marsh, Head of Supply Chain |

## Summary

At 02:40 on Monday 17 November 2025 the warehouse management system (WMS) at North DC was encrypted by ransomware. IT Security (Nadia Kowalczyk) isolated the site network at 03:15. Without the WMS the DC could not receive, pick or dispatch, and inbound supplier loads were turned away at the gate because they could not be booked in or traced.

The DC was closed to all movements from 17 to 21 November inclusive. Dispatch restarted on Saturday 22 November at about 50% of normal capacity, 80% on 23 November and full capacity from 24 November.

## Impact

- **Availability.** On-shelf availability across the 10 North DC stores fell from {pct(F['ev01_avail_prior'])} in the four weeks before the incident to {pct(F['ev01_avail_during'])} over 17 to 21 November. Daily availability: {prof}.
- **Both categories were hit.** Chilled Dairy availability fell to {pct(F['ev01_cat'].get('Chilled Dairy', 0))} and Fresh Produce to {pct(F['ev01_cat'].get('Fresh Produce', 0))}. Fast-selling lines such as milk go first because stores hold under two days of cover.
- **Lost sales.** {gbp(F['ev01_lost'])} of sales were lost at North DC stores between 17 and 21 November, rising to {gbp(F['ev01_lost_recovery'])} including the recovery period to 24 November.
- **DC waste.** {gbp(F['ev01_dc_waste'])} of stock was written off at North DC in the week 17 to 23 November, against a normal week of about {gbp(F['ev01_dc_waste_normal'])}. Produce and milk aged past their dispatchable life while the DC was frozen.
- **Rejected supplier deliveries.** {F['ev01_rejected_lines']:,} purchase order lines worth {gbp(F['ev01_rejected_value'])} at cost were turned away. Commercial confirmed the supplier agreements treat a DC closure as a retailer-side event, so suppliers are not penalised on OTIF for these lines.
- **Other DCs.** Midlands and South DC stores were unaffected (availability {pct(F['ev01_other_avail'])}). No stock was re-routed from other DCs because no failover process existed.

## Root causes

1. A remote-access account used by a WMS support contractor did not have multi-factor authentication.
2. The WMS had no warm standby. Recovery relied on rebuilding servers from backup, which took four days.
3. There was no documented procedure to serve North DC stores from Midlands DC, or to bring domestic dairy direct to stores.
4. Turning away inbound loads made recovery slower: the DC restarted with almost no stock.

## Actions agreed

| # | Action | Owner | Status |
|---|---|---|---|
| 1 | Enforce MFA on all third-party remote access | Nadia Kowalczyk | Complete (Dec 2025) |
| 2 | Warm-standby WMS for all three DCs | IT Infrastructure | North and South complete; Midlands included in the WMS upgrade planned for 12 to 14 October 2026 |
| 3 | DC failover procedure: Midlands DC to cover up to 25% of North DC chilled volume and 15% of produce volume | Tom Adeyemi, Network Planning | Complete; section 3 of the Contingency Playbook (v3.2, February 2026) |
| 4 | Direct-to-store dairy agreements with Pennine Dairies and Severn Vale Milk for Level 3 DC outages | Gareth Pryce, Supplier Relationships (Dairy) | Complete (Feb 2026) |
| 5 | Divert inbound loads to the nearest DC instead of rejecting them | DC General Managers | Complete; in Playbook section 3 |

## Lessons

Stores carry less than two days of cover on fresh and chilled lines. Any DC outage longer than 24 hours empties shelves, so the response must start on day 1, not when stores report gaps.
"""


def kb02(F):
    dc_rows = [(k, pct(a), gbp(l)) for k, a, l in F["ev02_dc"]]
    worst = F["ev02_dc"][0][0]
    canc = [f"{k} {c}" for k, n, c, d, s in F["ev02_sup"] if c > 0]
    south_story = check(F, "Iberian disruption hits South DC hardest")
    lean_story = check(F, "South DC imported availability falls")
    L = F["lean"]
    if south_story:
        why = f"""## Why South DC was hit hardest

All three DCs received the same late and short loads. The difference is buffer stock. On 5 January 2026 South DC moved to a lean safety stock policy of 0.5 days under the **South DC Inventory Reduction Programme**, while North and Midlands DCs kept 2.0 days. With 2 days of buffer, North and Midlands absorbed most 1 to 2 day delays; South DC ran out on the first late load."""
    else:
        why = f"""## Differences between DC networks

All three DCs received the same late and short loads. {worst} stores saw the lowest availability. South DC has run a lean 0.5-day safety stock since 5 January 2026 (North and Midlands keep 2.0 days), which limits its ability to absorb late loads."""
    if lean_story:
        why += f"""

The lean policy also shows outside the incident. Excluding this disruption, availability of imported products in South DC stores was {pct(L[('South DC', 2026)])} in January to September 2026, against {pct(L[('South DC', 2025)])} in the same months of 2025. North and Midlands DC stores held steady ({pct(L[('North DC', 2026)])} and {pct(L[('Midlands DC', 2026)])} in 2026)."""
    return f"""---
title: "Incident Report: Iberian Freight Disruption"
subtitle: "Meadowvale Grocers - Supply Chain Incident Review IR-2026-003"
date: "Final version, 22 April 2026"
---

| | |
|---|---|
| **Incident window** | 9 to 29 March 2026 (knock-on stock gaps to about 5 April) |
| **Cause** | French farmer protests blockading motorways and ports, combined with storm cancellations in the Bay of Biscay |
| **Suppliers affected** | Agro Levante S.L. (Murcia), Huerta del Sur Cooperativa (Huelva), Frutas Valencia S.A. (Valencia), Souss Valley Growers (Agadir, routes through Spain) |
| **Products affected** | {F['ev02_products']} Fresh Produce lines: lettuce, salad tomatoes, peppers, celery, strawberries, raspberries, blackberries, mixed berries, oranges, lemons, limes, nectarines, peaches, plums, cherries, baby plum tomatoes |
| **Severity** | High |
| **Incident owner** | Lucia Ferreira, Supplier Relationship Manager (Produce) |

## Summary

From 9 March, road freight from Spain and Morocco was held at blockades in south-west France, and several Biscay ferry sailings were cancelled. Purchase order lines from the four suppliers arrived on average {F['ev02_delay_min']:.1f} to {F['ev02_delay_max']:.1f} days late. {F['ev02_cancelled']} purchase order lines were cancelled outright{(' (' + ', '.join(canc) + ')') if canc else ''}. Around {pct(F['ev02_short_share'])} of lines that did arrive were short-shipped because product had deteriorated or been reallocated by the grower.

## Impact

- **Supplier performance.** Case fill from Spanish suppliers fell from {pct(F['ev02_fill_before'])} in February 2026 to {pct(F['ev02_fill_during'])} during the disruption. On-time-in-full fell from {pct(F['ev02_otif_before'])} to {pct(F['ev02_otif_during'])}.
- **Availability by DC network** (affected products, 9 March to 2 April):

{table(['DC network', 'Availability', 'Lost sales'], dc_rows)}

- **Waste.** {gbp(F['ev02_dc_waste'])} of affected product was written off at the DCs between 9 March and 5 April. Late loads arrived with less remaining shelf life, so stock that did arrive had to be cleared quickly.

{why}

## What worked and what did not

- Westland Glasshouse (Netherlands) supplied extra cherry tomatoes and red peppers within 48 hours via the Rotterdam to Harwich route, which was unaffected.
- No alternate source existed for strawberries, raspberries or stone fruit in March, when UK supply is out of season.
- Stores were not told which lines would be short, so customer-facing substitution signage went up late.

## Actions agreed

| # | Action | Owner | Status |
|---|---|---|---|
| 1 | Add an alternate-source list for every imported produce line (Playbook section 4) | Lucia Ferreira | Complete |
| 2 | Review the South DC Inventory Reduction Programme for imported produce | Tom Adeyemi | Open: proposal to restore 1.5 days of safety stock on imported lines at South DC, decision due October 2026 |
| 3 | Agro Levante improvement plan (chronic OTIF shortfall, see Supplier Agreements Summary) | Lucia Ferreira | In progress |
| 4 | Clarify force majeure: blockades were accepted as force majeure, so no service credits were claimed for 9 to 29 March | Commercial | Complete |
"""


def kb03(F):
    sup = F["ev03_sup"]
    sup_rows = [(k, f"{lt} days, {opw}x per week", gbp(l), pct(a)) for k, lt, opw, l, a in sup]
    best = max(sup, key=lambda x: x[4])
    shortest = min(sup, key=lambda x: x[1])
    lt_line = (f" {best[0]} recovered best because of its {best[1]}-day lead time and frequent ordering." if best is shortest else "")
    dcs = F["ev03_dc"]
    worst_dc = min(dcs, key=lambda x: x[2])
    dc_line = "; ".join(f"{k} {gbp(l)} (availability {pct(a)})" for k, l, a in dcs)
    south_line = (" The lean South DC safety stock made the shortfall worse in the South." if worst_dc[0] == "South DC" else "")
    return f"""---
title: "Post-Promotion Review: Big Pot Yoghurt Fortnight"
subtitle: "Meadowvale Grocers - Commercial and Supply Chain Review"
date: "Final version, 5 June 2026"
---

| | |
|---|---|
| **Promotion** | Big Pot Yoghurt Fortnight: 2 for £4 on large yoghurt pots |
| **Dates** | 4 to 17 May 2026, all 30 stores |
| **Products** | Greek Style Natural Yoghurt 500g, Greek Yoghurt 1kg (Attica Yoghurt S.A.); Natural Yoghurt 500g, Luxury Strawberry Yoghurt 450g (Cotswold Creamery); Skyr Natural 450g (Normandie Laiterie) |
| **Promotion owner** | Ben Whitfield, Promotions Manager, Dairy |
| **Review author** | Aisha Rahman, Demand Planning Lead |

## What happened

The promotion was agreed late, on 24 April, and entered in the promotions calendar. Its **sales uplift was never loaded into the replenishment forecast**: the uplift field was left at 1.0 (no uplift) because the promotion was created from a template after the forecast lock date. DC purchase orders and store orders therefore stayed close to baseline while demand more than doubled.

Attica Yoghurt has a 6-day lead time and accepts orders only on Mondays and Thursdays, so by the time stores reported gaps there was no way to recover inside the fortnight.

## Impact

- Big Pot availability across the promotion was **{pct(F['ev03_avail'])}** (normally about 95%).
- **{gbp(F['ev03_lost'])} of sales were lost** to stockouts, against {gbp(F['ev03_sold'])} actually sold.
- Over the fortnight the forecast was **{abs(100 * F['ev03_bias']):.0f}% below** customer demand; demand ran at about {F['ev03_ratio']:.1f} times the forecast even after the replenishment system's automatic correction. That correction learns from sales, and sales were capped by empty shelves, so it could not see the true demand.
- By DC network: {dc_line}.{south_line}

{table(['Supplier', 'Lead time and ordering', 'Lost sales', 'Availability'], sup_rows)}
{lt_line}

## Root causes

1. No gate check that a promotion's uplift is in the forecast before launch.
2. Promotions were allowed to be agreed inside the supplier's lead-time window.
3. Store teams had no early-warning report for promoted lines running at low cover.

## Actions agreed

| # | Action | Owner |
|---|---|---|
| 1 | Promotion gate check two weeks before launch: uplift loaded, supplier confirmed volumes in writing | Aisha Rahman |
| 2 | Promotions on suppliers with lead times of 4 days or more must be agreed at least 6 weeks ahead | Ben Whitfield |
| 3 | Daily "promoted lines below 1 day of cover" alert to store and DC managers | BI team (Qlik) |
| 4 | Replenishment to use estimated demand, not sales, when a line was out of stock | Demand Planning |
"""


def kb04(F):
    pk = F["ev04_peak"]
    reg = F["ev04_region"]
    worst = reg[0]
    others = "; ".join(f"{k} {gbp(l)} ({pct(a)})" for k, l, a in reg[1:])
    return f"""---
title: "Post-Event Review: July 2026 Heatwave"
subtitle: "Meadowvale Grocers - Supply Chain Event Review"
date: "Final version, 14 August 2026"
---

| | |
|---|---|
| **Event window** | 13 to 22 July 2026 |
| **Peak maximum temperatures** | South {pk.get('South', 0):.1f}C, Midlands {pk.get('Midlands', 0):.1f}C, North {pk.get('North', 0):.1f}C |
| **Severity** | High |
| **Review author** | Aisha Rahman, Demand Planning Lead |

## Summary

A ten-day heatwave pushed daily maximum temperatures well above normal across England. Demand for cold and summer lines surged. The replenishment forecast uses seasonal normal temperatures, so it did not anticipate the spike and corrected only gradually.

## Demand

Average daily customer demand during the heatwave compared with the two weeks before:

{table(['Subcategory', 'Demand change'], [(k, chg(v)) for k, v in F['ev04_demand']])}

Across both summers, milk demand per store is about {abs(100 * F['milk_hot_uplift']):.0f}% {'higher' if F['milk_hot_uplift'] >= 0 else 'lower'} on days of 28C or more than on other summer days.

## Supply

Domestic dairy suppliers could flex volumes by only about 10% at short notice. As orders surged, the share of ordered units actually delivered over 13 to 23 July fell to {join_and(f'{pct(v)} for {k}' for k, v in F['ev04_fill'])}.

## Impact

- Availability fell most for {join_and(f'{k} ({pct(b)} to {pct(d)})' for k, b, d in F['ev04_avail'])}.
- **{worst[0]} was hit hardest**: {gbp(worst[1])} of lost sales and {pct(worst[2])} availability, against {others}.
- Express (convenience) stores ran out first because they hold the least cover. {F['ev04_milk_store']} ran out of Semi-Skimmed Milk 4 pints on {F['ev04_milk_days']} days in July.

## Actions agreed

| # | Action | Owner |
|---|---|---|
| 1 | Heat protocol (Playbook section 5): when the Met Office forecasts 28C or more for 2 or more consecutive days in a region, apply forecast uplifts and notify dairy suppliers 72 hours ahead | Aisha Rahman |
| 2 | Negotiate a surge clause with domestic dairy suppliers: +25% volume with 5 days' notice | Gareth Pryce |
| 3 | Add the weather forecast as an input to the stockout risk model in Qlik Predict | BI team |
"""


def kb05(F):
    prods = F["ev05_prod"]
    plist = "; ".join(f"{k} {pct(a)} ({gbp(l)} lost sales)" for k, a, l in prods)
    zero = [k for k, c in F["ev05_dc_cover"] if c < 0.5]
    have = [k for k, c in F["ev05_dc_cover"] if c >= 0.5]
    stock_line = ""
    if zero:
        stock_line += f" DC stock of {join_and(zero)} was effectively zero."
    if have:
        stock_line += f" Late deliveries meant the DCs held some stock of {join_and(have)}."
    return f"""---
title: "Supplier Performance Notice: Souss Valley Growers"
subtitle: "Meadowvale Grocers - Supplier Relationship Management"
date: "Issued 28 September 2026 - status OPEN"
---

| | |
|---|---|
| **Supplier** | Souss Valley Growers, Agadir, Morocco (supplier ID SUP04) |
| **Issue start** | 18 September 2026 |
| **Status** | Ongoing |
| **Products** | Raspberries 150g, Blackberries 150g, Baby Plum Tomatoes 325g |
| **Owner** | Lucia Ferreira, Supplier Relationship Manager (Produce) |

## Issue

Souss Valley Growers reported a labour shortage at its Agadir packhouse from mid-September, following the end of the summer contract-labour season and a dispute over overtime rates. Loads are running 2 to 4 days late and are heavily short-shipped.

## Performance

- On-time-in-full fell from {pct(F['ev05_otif_aug'])} in August 2026 to {pct(F['ev05_otif_sep'])} in September 2026, against a contracted target of 92%.
- Availability from 18 to 30 September: {plist}.
- At the end of September, {F['ev05_overdue']} Souss Valley purchase order lines were overdue.{stock_line}

## Actions

1. Daily call with Souss Valley's commercial director until performance recovers.
2. Activate alternate sources (Playbook section 4): Huerta del Sur Cooperativa for raspberries (limited volume until its autumn crop in November); Westland Glasshouse for baby plum tomatoes.
3. Service credits apply from 18 September: labour disputes are excluded from force majeure under the supplier agreement.
4. Review whether to dual-source raspberries permanently.

The stockout risk model (Qlik Predict) is expected to score the Souss Valley lines as the highest-risk products for the week of 28 September.
"""


def kb06(F):
    return """---
title: "Supply Chain Contingency Playbook"
subtitle: "Meadowvale Grocers - Fresh Produce and Chilled Dairy"
date: "Version 3.4, last updated 20 August 2026 (owner: Helen Marsh, Head of Supply Chain)"
---

## Change log

| Version | Date | Change |
|---|---|---|
| 3.2 | 2 February 2026 | DC failover, inbound diversion and direct-to-store dairy added after the North DC cyber incident |
| 3.3 | 22 April 2026 | Alternate-source list added after the Iberian freight disruption |
| 3.4 | 20 August 2026 | Promotion gate check (Big Pot Yoghurt review) and heat protocol (July 2026 heatwave review) added |

## 1. Purpose and scope

This playbook sets out how Meadowvale Grocers responds to disruptions in the Fresh Produce and Chilled Dairy supply chain: DC outages, supplier and transport failures, weather-driven demand surges and promotion planning failures. It covers our 3 DCs (North DC Doncaster, Midlands DC Daventry, South DC Basingstoke) and 30 stores.

## 2. Roles and escalation

| Role | Name | Responsibility |
|---|---|---|
| Head of Supply Chain | Helen Marsh | Declares Level 3 incidents; approves cross-DC re-routing |
| Network Planning Manager | Tom Adeyemi | Runs the incident cell; capacity and re-routing decisions |
| Supplier Relationship Manager, Produce | Lucia Ferreira | Produce supplier escalation and alternate sources |
| Supplier Relationship Manager, Dairy | Gareth Pryce | Dairy supplier escalation, surge and direct-to-store |
| Demand Planning Lead | Aisha Rahman | Forecast overrides, heat protocol, promotion gate |
| DC General Managers | per site | Site operations, inbound diversion |

**Severity levels**

- **Level 1**: disruption under 12 hours, or affecting one supplier with under 1 day of impact. Managed by the DC or category team.
- **Level 2**: disruption of 12 to 48 hours, or availability below 90% in any DC network for a category. Incident cell convened daily.
- **Level 3**: disruption over 48 hours, a DC unable to dispatch, or availability below 75% in any DC network. Head of Supply Chain declares; incident cell twice daily; executive update daily.

Stores hold less than two days of cover on fresh and chilled lines, so any DC outage expected to exceed 24 hours is treated as Level 3 from the start.

## 3. DC outage

1. **Inbound:** do not reject supplier loads. Divert them to the nearest operating DC (North to Midlands, Midlands to North or South, South to Midlands).
2. **Failover:** the nearest DC serves the affected stores up to its spare capacity. Midlands DC can cover up to 25% of North DC chilled dairy volume and 15% of produce volume for up to 5 days. North DC can cover up to 20% of Midlands DC volume; South DC up to 15% of Midlands DC volume. Priority for failover volume: milk, bananas, salad, yoghurt, then other lines by rate of sale; Large stores first, then Metro, then Express.
3. **Direct-to-store dairy:** for Level 3 outages, Pennine Dairies and Severn Vale Milk deliver milk direct to stores within 24 hours under the direct-to-store agreements (February 2026).
4. **Planned downtime** (for example a system upgrade): build store cover on long-life lines (cheese, butter, apples, citrus, root vegetables, plant-based drinks) by 1.5 days before cut-over, and arrange direct-to-store dairy for the outage days.

## 4. Supplier or transport disruption

**Triggers:** a supplier's on-time-in-full below 80% for two consecutive weeks; any load more than 48 hours late; or a supplier warning of a disruption.

**Actions:** notify the Supplier Relationship Manager; switch volume to the alternate source; place stores on substitution signage for affected lines.

| Primary supplier | Products | Alternate |
|---|---|---|
| Agro Levante S.L. (Spain) | Lettuce, salad tomatoes, peppers, celery | Westland Glasshouse (tomatoes, peppers, year round); Cornish Leaf Co (lettuce, May to October) |
| Huerta del Sur Cooperativa (Spain) | Strawberries, mixed berries | No alternate November to April; Cornish Leaf Co partner growers May to September |
| Frutas Valencia S.A. (Spain) | Citrus, stone fruit | Cape Citrus Exporters (citrus); no alternate for stone fruit |
| Souss Valley Growers (Morocco) | Raspberries, blackberries, baby plum tomatoes | Huerta del Sur (raspberries, limited); Westland Glasshouse (baby plum tomatoes) |
| Attica Yoghurt S.A. (Greece) | Greek yoghurt, halloumi, feta | Cotswold Creamery (Greek-style natural only) |
| Rift Valley Fresh (Kenya) | Herbs, fine beans, tenderstem | Fenland Fresh Produce (herbs, summer only) |

## 5. Weather (heat protocol)

When the Met Office forecasts a maximum of **28C or more for 2 or more consecutive days** in a region:

- Apply forecast uplifts for the hot days: milk +25%, yoghurt +40%, cream +30%, salad and leaves +30%, berries and stone fruit +20%.
- Give domestic dairy suppliers 72 hours' notice. Current contracts allow only +10% volume at 48 hours' notice; a +25% surge clause with 5 days' notice is being negotiated.
- Prioritise Express stores for top-up deliveries: they hold the least cover and run out first.

## 6. Promotions

- Every promotion must pass a gate check two weeks before launch: forecast uplift loaded and supplier volume confirmed in writing.
- Promotions on suppliers with a lead time of 4 days or more must be agreed at least 6 weeks ahead.
- A daily alert lists promoted lines with under 1 day of store cover.

## 7. Monitoring

The Qlik supply chain app is the single source for availability, OTIF, waste and cover. The stockout risk model (Qlik Predict) is scored every Monday; any store-product with a predicted stockout probability above 70% is reviewed by the category team that day.
"""


def kb07(F):
    fm = F["avail_format"]
    L = F["lean"]
    events = []
    if check(F, "Iberian disruption hits South DC hardest"):
        events.append("the Iberian disruption")
    if min(F["ev03_dc"], key=lambda x: x[2])[0] == "South DC":
        events.append("the Big Pot Yoghurt promotion")
    if F["ev04_region"][0][0] == "South":
        events.append("the July heatwave")
    ev_line = f" South DC was also the worst-hit network in {join_and(events)}." if events else ""
    return f"""---
title: "Inventory and Replenishment Policy"
subtitle: "Meadowvale Grocers - Fresh Produce and Chilled Dairy"
date: "Version 2.4, effective 5 January 2026 (owner: Tom Adeyemi, Network Planning)"
---

## 1. Network

Meadowvale Grocers runs 30 stores replenished daily from three distribution centres:

| DC | Location | Stores served |
|---|---|---|
| North DC | Doncaster | 10 (4 Large, 3 Metro, 3 Express) |
| Midlands DC | Daventry | 10 (4 Large, 3 Metro, 3 Express) |
| South DC | Basingstoke | 10 (4 Large, 3 Metro, 3 Express) |

Store formats: **Large** superstores (45,000 to 55,000 sq ft, full range of 121 lines), **Metro** mid-size stores (about 20,000 sq ft, about 86% of the range) and **Express** convenience stores (about 3,000 sq ft, about 55% of the range).

## 2. Store replenishment

Stores order every day for delivery the next morning. The order brings stock up to the next day's forecast plus a format safety buffer:

| Format | Target cover (days) |
|---|---|
| Large | 1.9 |
| Metro | 1.75 |
| Express | 1.45 |

Orders are rounded up to whole cases. Express stores run the lowest cover because of limited backroom and chiller space; over the last 12 months Express availability was {pct(fm.get('Express', 0))}, against {pct(fm.get('Metro', 0))} for Metro and {pct(fm.get('Large', 0))} for Large stores.

## 3. DC safety stock

DCs order from suppliers on each supplier's order days. Target stock covers the supplier lead time, the gap until the next order and a safety stock, capped where shelf life is short.

| DC | Safety stock to 4 Jan 2026 | Safety stock from 5 Jan 2026 |
|---|---|---|
| North DC | 2.0 days | 2.0 days |
| Midlands DC | 2.0 days | 2.0 days |
| South DC | 2.0 days | **0.5 days** |

**South DC Inventory Reduction Programme.** From 5 January 2026, South DC moved to a lean 0.5-day safety stock to cut working capital and DC waste, approved as a 12-month trial. Availability of imported products in South DC stores was {pct(L.get(('South DC', 2026), 0))} in January to September 2026 (excluding the Iberian disruption), against {pct(L.get(('South DC', 2025), 0))} in the same months of 2025.{ev_line} A proposal to restore 1.5 days of safety stock on imported lines is due for decision in October 2026.

## 4. KPI definitions

- **Availability (on-shelf availability):** share of open store-product-days with no stockout. Target 97%.
- **Stockout (out of stock):** a store-product-day where demand went unmet or closing stock was zero.
- **Lost sales:** unmet customer demand multiplied by the selling price.
- **Waste:** stock written off because it expired or was damaged, at cost; store and DC waste combined. Target below 3.0% of sales for Fresh Produce and below 1.0% for Chilled Dairy. Last 12 months: Fresh Produce {pct(F['waste_pct'].get('Fresh Produce', 0))}, Chilled Dairy {pct(F['waste_pct'].get('Chilled Dairy', 0))}.
- **Days of cover:** stock divided by average daily sales (stores) or average daily dispatches (DCs).
- **OTIF (on time in full):** share of purchase order lines delivered on or before the promised date with the full quantity. Cancelled and rejected lines count as failures.
- **DC fill rate to stores:** units dispatched as a share of units ordered by stores.
- **Forecast accuracy:** 1 minus weighted absolute percentage error against customer demand.

## 5. Forecasting

The replenishment forecast combines each store-product's base rate of sale, day of week, seasonality, holidays and planned promotion uplift. It assumes seasonal normal temperatures. A daily correction adjusts the forecast toward recent sales; because sales are capped when a shelf is empty, this correction cannot see demand during stockouts.
"""


def kb08(F):
    rows = []
    for s in C.SUPPLIERS:
        sid, name, country, origin, route, lt, days, arr, ot, inf, tgt = s
        dn = ",".join(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][i] for i in days)
        surge = ("+10% at 48h notice" if sid in ("SUP13", "SUP14", "SUP15")
                 else "+15% at 72h notice" if country == "United Kingdom" else "+10% at 5 days notice")
        rows.append((name, country, lt, dn, f"{tgt}%", surge))
    watch = []
    for k, o, t in F["otif_l12"][:3]:
        if k == "Agro Levante S.L.":
            watch.append(f"- **Agro Levante S.L.** was below its {t * 100:.0f}% target in {F['agro_months_below']} of the last {F['agro_months']} months; OTIF over the last 12 months is {pct(o)} and its best month was {pct(F['agro_best_month'])}. It has been on a formal improvement plan since April 2026. Service credits are claimed every month except March 2026 (force majeure, Iberian blockades). A re-tender for lettuce and peppers is planned if OTIF has not reached 85% by October 2026.")
        elif k == "Souss Valley Growers":
            watch.append(f"- **Souss Valley Growers** runs at {pct(o)} over the last 12 months against {t * 100:.0f}%, and fell to {pct(F['ev05_otif_sep'])} in September 2026 because of a packhouse labour shortage (not force majeure, so credits apply). See the Supplier Performance Notice of 28 September 2026.")
        else:
            watch.append(f"- **{k}** runs at {pct(o)} against a {t * 100:.0f}% target over the last 12 months.")
    met = F["otif_2026_met"]
    met_line = ("; ".join(f"{k} ({pct(o)} vs {t * 100:.0f}%)" for k, o, t in met) + ".") if met else "None."
    return f"""---
title: "Supplier Agreements Summary"
subtitle: "Meadowvale Grocers - Fresh Produce and Chilled Dairy suppliers"
date: "As at 1 September 2026 (owners: Lucia Ferreira, Produce; Gareth Pryce, Dairy)"
---

## Standard terms (all suppliers)

- **OTIF target:** each supplier has a contracted on-time-in-full target, measured monthly on purchase order lines by promised delivery date.
- **Service credits:** for every percentage point a supplier is below its OTIF target in a month, a credit of 0.5% of that month's invoice value is due, capped at 5%.
- **Force majeure:** no service credits for events outside the supplier's control, such as blockades, port closures and severe weather. Labour disputes and staffing shortages at the supplier's own sites are **not** force majeure.
- **Retailer-side events:** lines rejected because a Meadowvale DC was closed are excluded from the supplier's OTIF and credits.
- **Improvement plans:** a supplier more than 10 points below target for three consecutive months is placed on a formal improvement plan; failure to recover within six months triggers re-tender.

## Supplier terms

{table(['Supplier', 'Country', 'Lead time (days)', 'Order days', 'OTIF target', 'Surge capacity'], rows)}

## Suppliers on watch (lowest OTIF, last 12 months)

{chr(10).join(watch)}

## Suppliers meeting target in 2026 (January to September)

{met_line}
"""


def kb09(F):
    mids = [s[1] for s in C.STORES if s[4] == "DC02"]
    return f"""---
title: "Midlands DC WMS Upgrade: Cut-over Contingency Plan"
subtitle: "Meadowvale Grocers - DRAFT for decision"
date: "Draft v0.3, 25 September 2026 (owner: Tom Adeyemi, Network Planning)"
---

## Background

Midlands DC (Daventry) will cut over to a new warehouse management system, with a warm standby, from **12 to 14 October 2026**. This completes action 2 from the North DC cyber incident review. The DC will be unable to dispatch to stores for up to three days, a planned **Level 3** event under the Contingency Playbook.

Midlands DC serves 10 stores: {join_and(mids)}.

## Unmitigated risk

Using the what-if scenario in the Qlik supply chain app (stock position at close of {F['data_end'].day} {F['data_end'].strftime('%B %Y')}, 28-day average demand):

- A 3-day outage would cause stockouts in **{F['ev06_stores']} of {F['ev06_stores_total']} Midlands stores**, affecting **{F['ev06_lines']:,} of {F['ev06_lines_total']:,}** store-product lines.
- Estimated lost sales: **about {gbp(F['ev06_lost'])}**.
- First stockouts would start on **day {F['ev06_first_day']}**, because stores hold under two days of cover on most fresh and chilled lines.

For comparison, the unplanned 5-day North DC outage in November 2025 cost {gbp(F['ev01_lost'])} in lost sales during the outage and {gbp(F['ev01_lost_recovery'])} including recovery.

## Mitigation options (for decision)

| Option | Description | Indicative effect | Cost / risk |
|---|---|---|---|
| A | Build store cover by 1.5 days on long-life lines before cut-over (cheese, butter, apples and pears, citrus, root veg, plant-based drinks) | Removes most risk on these lines | Low extra waste risk for long-life lines; chiller space at Express stores is tight |
| B | Direct-to-store milk from Pennine Dairies and Severn Vale Milk for the 3 days | Protects the highest-selling lines | Supplier surcharge; needs store receiving slots |
| C | North DC covers the 4 Large Midlands stores for chilled dairy (up to 20% of Midlands volume) | Partial protection in the biggest stores | North DC overtime; longer trunking |
| D | Schedule cut-over for Monday to Wednesday to avoid the weekend peak | Lower demand during the outage | Already assumed |

**Recommendation (draft):** A + B + D, with C as a fallback if the cut-over overruns.

## Open questions

1. Can Express stores hold the extra cover in the chillers?
2. Do we pause promotions on Midlands-served lines for the week of 12 October?
3. Should the South DC lean safety stock decision (due October 2026) be taken before the cut-over, given South DC may need to support Midlands?
"""


DOCS = [
    ("KB01_Incident_Report_North_DC_Cyber_Incident_Nov2025", kb01),
    ("KB02_Incident_Report_Iberian_Freight_Disruption_Mar2026", kb02),
    ("KB03_Post_Promotion_Review_Big_Pot_Yoghurt_May2026", kb03),
    ("KB04_Post_Event_Review_July2026_Heatwave", kb04),
    ("KB05_Supplier_Performance_Notice_Souss_Valley_Sep2026", kb05),
    ("KB06_Supply_Chain_Contingency_Playbook", kb06),
    ("KB07_Inventory_and_Replenishment_Policy", kb07),
    ("KB08_Supplier_Agreements_Summary", kb08),
    ("KB09_Midlands_DC_WMS_Upgrade_Contingency_Plan_DRAFT", kb09),
]

FOOT = "Meadowvale Grocers is a fictional retailer. All people, suppliers and figures are invented for demonstration purposes."


# ------------------------------------------------------------------ Markdown-lite to PDF (ReportLab)
def _inline(s):
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)


def render_pdf(md, path):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable,
                                    ListItem, HRFlowable, KeepTogether)
    green, ink, grey, rule = colors.HexColor("#1f4d38"), colors.HexColor("#1d2329"), colors.HexColor("#5b6670"), colors.HexColor("#d6dde3")
    st = {
        "title": ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=green, spaceAfter=4),
        "sub": ParagraphStyle("s", fontName="Helvetica", fontSize=10.5, leading=14, textColor=grey),
        "date": ParagraphStyle("d", fontName="Helvetica", fontSize=9, leading=12, textColor=grey, spaceAfter=6),
        "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=green, spaceBefore=12, spaceAfter=5),
        "p": ParagraphStyle("p", fontName="Helvetica", fontSize=9.6, leading=13.5, textColor=ink, spaceAfter=6, alignment=TA_LEFT),
        "cell": ParagraphStyle("c", fontName="Helvetica", fontSize=8.6, leading=11, textColor=ink),
        "cellh": ParagraphStyle("ch", fontName="Helvetica-Bold", fontSize=8.6, leading=11, textColor=ink),
    }
    meta, body = {}, md
    m = re.match(r"---\n(.*?)\n---\n", md, re.S)
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip().strip('"')
        body = md[m.end():]
    story = [Paragraph(_inline(meta.get("title", "")), st["title"])]
    if meta.get("subtitle"):
        story.append(Paragraph(_inline(meta["subtitle"]), st["sub"]))
    if meta.get("date"):
        story.append(Paragraph(_inline(meta["date"]), st["date"]))
    story.append(HRFlowable(width="100%", thickness=2, color=green, spaceAfter=10))
    width = A4[0] - 36 * mm
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1; continue
        if ln.startswith("## "):
            story.append(Paragraph(_inline(ln[3:]), st["h2"]))
            story.append(HRFlowable(width="100%", thickness=0.6, color=rule, spaceAfter=4)); i += 1; continue
        if ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                is_sep = any(cells) and all(re.fullmatch(r":?-+:?", c) for c in cells)
                if not is_sep:
                    rows.append(cells)
                i += 1
            has_header = any(rows[0])
            data_rows = rows if has_header else rows[1:]
            ncol = max(len(r) for r in data_rows)
            lens = [max(len(re.sub(r"\*", "", r[c])) if c < len(r) else 0 for r in data_rows) for c in range(ncol)]
            lens = [min(max(l, 6), 70) for l in lens]
            colw = [width * l / sum(lens) for l in lens]
            tdata = []
            for ri, r in enumerate(data_rows):
                style = st["cellh"] if has_header and ri == 0 else st["cell"]
                tdata.append([Paragraph(_inline(r[c]) if c < len(r) else "", st["cellh"] if (not has_header and c == 0) else style)
                              for c in range(ncol)])
            t = Table(tdata, colWidths=colw, repeatRows=1 if has_header else 0)
            ts = [("GRID", (0, 0), (-1, -1), 0.5, rule), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                  ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
            if has_header:
                ts.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9f1ec")))
            else:
                ts.append(("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f6f4")))
            t.setStyle(TableStyle(ts))
            story += [t, Spacer(1, 7)]
            continue
        if re.match(r"(- |\d+\. )", ln):
            numbered = bool(re.match(r"\d+\. ", ln))
            items = []
            while i < len(lines) and re.match(r"(- |\d+\. )", lines[i]):
                txt = re.sub(r"^(- |\d+\. )", "", lines[i])
                items.append(ListItem(Paragraph(_inline(txt), st["p"]), leftIndent=12))
                i += 1
            story.append(ListFlowable(items, bulletType="1" if numbered else "bullet", start="1" if numbered else None,
                                      bulletFontSize=8 if not numbered else 9, leftIndent=14, bulletFontName="Helvetica"))
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"(## |\||- |\d+\. )", lines[i]):
            para.append(lines[i].strip()); i += 1
        story.append(Paragraph(_inline(" ".join(para)), st["p"]))

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(grey)
        canvas.drawString(18 * mm, A4[1] - 11 * mm, "Meadowvale Grocers - Internal")
        canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 11 * mm, f"Page {doc.page}")
        canvas.drawString(18 * mm, 10 * mm, FOOT)
        canvas.restoreState()

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm,
                            bottomMargin=18 * mm, title=meta.get("title", ""), author="Meadowvale Grocers (fictional)")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)


def build(F, out_dir):
    md_dir = os.path.join(out_dir, "markdown")
    os.makedirs(md_dir, exist_ok=True)
    for name, fn in DOCS:
        md = fn(F)
        open(os.path.join(md_dir, name + ".md"), "w", encoding="utf-8").write(md.strip() + f"\n\n*{FOOT}*\n")
        render_pdf(md, os.path.join(out_dir, name + ".pdf"))
    return len(DOCS)
