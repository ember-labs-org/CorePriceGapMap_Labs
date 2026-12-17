# Methodology: Core Price Gap Map

## What the tool shows

The map colours each of the 12 Core countries by how far its average day-ahead power price sat above or below the Core average in a calendar year or quarter. Clicking a country shows which grid elements (lines, cross-border lines, phase shifters, transformers and trade limits) pushed its price up or down, in €/MWh. The tool is for people who work on grid investment and grid optimisation, such as transmission system operators, who want to see where bottlenecks are and what they cost.

## Data sources

| Dataset | Source (with link) | Licence | Last updated | How it is used |
| :-- | :-- | :-- | :-- | :-- |
| Day-ahead prices, Core countries | [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/), via Ember's internal price data (BigQuery `price.mart_price_country_hourly`) | **To be confirmed with Ember's data team before publication** | 17 December 2026 | Country prices and the Core average |
| Core day-ahead flow-based results (active constraints, shadow prices, zone PTDFs, alpha factor) | [JAO Publication Tool](https://publicationtool.jao.eu/core/) | **To be confirmed (JAO terms of use)** | 16 November 2026 | Hours each element was full, and each element's effect on prices |
| JAO full CNE list and Core Static Grid Model | [JAO](https://www.jao.eu/) | **To be confirmed (JAO terms of use)** | Release 9 | Element types (line, tie-line, transformer, phase shifter) |
| Country boundaries | [Natural Earth](https://www.naturalearthdata.com/) | Public domain | — | The map |

Every dataset must have a licence that allows Ember to use and republish it. Until the two entries marked "to be confirmed" are cleared, `data/data.json` is not published in this repo.

## How the data is processed

1. **Monthly prices.** `scripts/prices.sql` averages the hourly day-ahead price of each Core country for each month (a simple average of hours, not weighted by demand). Germany and Luxembourg share one price zone, shown as Germany.
2. **Quarters and years.** A quarter or year is the simple average of its monthly prices. The Core average is the simple average of the 12 countries. The gap shown on the map is a country's price minus the Core average. Done in `scripts/build_data.py`.
3. **Hours full.** `scripts/cne_quarters_all.py` takes every binding row of JAO's active constraints from Q3 2022 and adds up, per element and calendar quarter, the time it was binding. Each binding row counts its period length: 1 hour until 30 September 2025, 15 minutes after. An element binding under two contingencies (or in both directions) in the same period counts twice; this happens in about 1.4% of element-periods.
4. **Price effect of each element.** `scripts/cne_price_effect_quarters.py` uses the fact that, in flow-based market coupling, each zone's price equals a common price minus the sum over binding constraints of their shadow price times the zone's PTDF on that constraint. For each binding constraint k, time unit t and Core zone z:

   effect = −(shadow price ÷ alpha) × (PTDF of z on k − average PTDF of the 12 Core zones on k)

   A positive effect means the element raised that country's price above the Core average. JAO publishes shadow prices scaled by an alpha factor, so they are divided by alpha. Where JAO publishes no alpha (before 27 March 2023), it is estimated per time unit from price gaps between zones. Effects are averaged over every time unit in each month (zero when the element is not binding), and a quarter is the simple average of its months, the same way as prices. Effects below €0.01/MWh are left out.
5. **Tool data.** `scripts/build_data.py` combines the prices, hours and price effects into `data/data.json`, with element names tidied for reading (for example, RTE's "L 400kV N0 2 CREYS-ST-VULBAS-OUEST" becomes "Creys – Saint-Vulbas 2"). Rating labels (fixed, seasonal or dynamic) come from the DLR in Core map data and are only available for elements on that map.

## Updating the data

Quarterly:

1. Download the new quarter's JAO data and re-run the DLR in Core pipeline, then `cne_quarters_all.py` and `cne_price_effect_quarters.py`.
2. Run `scripts/prices.sql` in BigQuery and save the result as `prices.csv`.
3. Run `scripts/build_data.py` (see `scripts/README.md`) to write `data/data.json`.
4. Check the effect-sum check printed by `cne_price_effect_quarters.py`, then commit and push.

## Assumptions and limitations

- **Simple averages.** Prices are not weighted by demand, so the Core average treats small and large countries equally.
- **How well the effects add up.** From 2023, the effects of all elements add up to each country's actual gap within about €2/MWh in most quarters. In the second half of 2022 every country is off by the same amount (about €13.6/MWh in Q3 and €5 in Q4). Poland's gap is often only partly explained, sometimes by a wide margin. The tool says so whenever more than €2/MWh of a gap is unexplained.
- **Coverage.** Grid element data runs to 16 November 2026, while prices run to 17 December 2026, so the latest quarter is incomplete and partly mismatched.
- **Elements listed by grid operator.** Each element is listed under the country of the grid operator that submits it to JAO. A cross-border line often appears twice, once from each operator, because JAO reports it that way.
- **One element at a time.** Price effects show what each binding constraint contributed to the prices that cleared. They do not show what prices would have been if one element had more capacity, because the market would then clear differently.
- **Not Ember analysis.** The tool shows data. It does not present findings or conclusions as Ember's view.

## Disclosure of AI use

> Front-end and data-processing scripts built with AI. Data, method and results curated and verified by humans.

As per Ember's AI use policy, responsibility for the quality and accuracy of the output lies with the author.

Use the same wording in `CREDITS.md` and in the tool's credits block, so the disclosure is visible inside the tool too.

## Contact

Tom Rigter, {{OWNER_EMAIL}}
