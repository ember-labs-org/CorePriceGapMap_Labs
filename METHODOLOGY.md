# Methodology: Core Price Gap Map

## What the tool shows

The map colours each of the 12 Core countries, or each of the 12 Nordic bidding zones, by how far its average day-ahead power price sat above or below its regional average (Core or Nordic) in a calendar year or quarter. Clicking a country or zone shows the price effect of each grid element (lines, corridors, DC links, phase shifters, transformers and trade limits) on it, in €/MWh. The tool is for people who work on grid investment and grid optimisation, such as transmission system operators, who want to see where bottlenecks are and what they cost.

## Data sources

| Dataset | Source (with link) | Licence | Last updated | How it is used |
| :-- | :-- | :-- | :-- | :-- |
| Day-ahead prices, Core countries | [Ember, European Wholesale Electricity Price Data](https://ember-energy.org/data/european-wholesale-electricity-price-data/) (hourly prices, from the ENTSO-E Transparency Platform) | Ember data | 25 December 2026 | Country prices and the Core average |
| Core day-ahead flow-based results (active constraints, shadow prices, zone PTDFs, alpha factor) | [JAO Publication Tool](https://publicationtool.jao.eu/core/) | **Permission requested from JAO** | 16 November 2026 | Hours each element was binding, and each element's price effect |
| JAO list of network elements and Core Static Grid Model | [JAO](https://www.jao.eu/) | **Permission requested from JAO** | Release 9 | Element types (line, tie-line, transformer, phase shifter) |
| Day-ahead prices, Nordic bidding zones | [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/) | ENTSO-E terms of use | 25 December 2026 | Zone prices and the Nordic average |
| Nordic day-ahead flow-based results (binding constraints, shadow prices, zone PTDFs) | [JAO Publication Tool, Nordic](https://publicationtool.jao.eu/nordic/) | **Permission requested from JAO** | 22 December 2026 | Hours each element was binding, and each element's price effect |
| Nordic bidding-zone outlines | [Electricity Maps](https://github.com/electricitymaps/electricitymaps-contrib) | AGPL-3.0, **to be checked before publishing** | — | The Nordic map |
| Country boundaries | [Natural Earth](https://www.naturalearthdata.com/) | Public domain | — | The map |

Every dataset must have a licence that allows Ember to use and republish it. Until JAO has replied, `data/data.json` is not published in this repo.

## How the data is processed

1. **Monthly prices.** For each Core country and month, the hourly day-ahead prices are averaged (a simple average of hours, not weighted by demand). Germany and Luxembourg share one price zone, shown as Germany. Ember's published monthly prices are weighted by demand, so they differ slightly from the figures here.
2. **Quarters and years.** A quarter or year is the simple average of its monthly prices. The Core average is the simple average of the 12 countries. The gap shown on the map is a country's price minus the Core average.
3. **Hours binding.** For every grid element in JAO's active constraints from Q3 2022, the time it was binding is added up per calendar quarter. Each binding row counts its period length: 1 hour until 30 September 2025, 15 minutes after. An element binding under two contingencies (or in both directions) in the same period counts twice; this happens in about 1.4% of element-periods.
4. **Price effect of each element.** In flow-based market coupling, each zone's price equals a common price minus the sum over binding constraints of their shadow price times the zone's PTDF on that constraint. For each binding constraint k, time unit t and Core zone z:

   effect = −(shadow price ÷ alpha) × (PTDF of z on k − average PTDF of the 12 Core zones on k)

   A positive effect means the element raised that country's price above the Core average. JAO publishes shadow prices scaled by an alpha factor, so they are divided by alpha. Where JAO publishes no alpha (before 27 March 2023), it is estimated per time unit from price gaps between zones. Effects are averaged over every time unit in each month (zero when the element is not binding), and a quarter is the simple average of its months, the same way as prices. Effects below €0.01/MWh are left out. The tool lists only elements with an effect of €0.50/MWh or more (up or down) on the selected country or zone; the total shown above the list includes all elements.
5. **Tool data.** Prices, hours and price effects are combined into one file, with element names tidied for reading (for example, "L 400kV N0 2 CREYS-ST-VULBAS-OUEST" becomes "Creys – Saint-Vulbas 2"). Rating labels (fixed, seasonal or dynamic) are shown only for elements that could be matched to a location.

The scripts for steps 3 to 5 are in `scripts/`.

## Nordic region

The Nordic view uses the same method, with its own regional average: the simple average of the 12 Nordic bidding zones (DK1, DK2, FI, NO1–NO5, SE1–SE4). Core and the Nordics are separate capacity calculation regions, each with its own flow-based model, so each region's price effects add up to gaps against its own average only. The two regions are linked mainly by DC cables whose capacity is calculated outside both flow-based models.

- **Period.** Nordic flow-based market coupling started on 29 October 2024, so the Nordic view starts in November 2024.
- **Prices.** Hourly ENTSO-E day-ahead prices per bidding zone (15-minute prices averaged to the hour), averaged by month, then by quarter or year as for Core.
- **Price effects.** The same formula as for Core, using JAO's Nordic shadow prices and zone PTDFs. No alpha scaling is applied.
- **Element names.** JAO publishes most Nordic grid elements under codes rather than names, and the codes change over time. Unnamed elements are therefore grouped by grid operator and bidding zone(s), for example "SE3 internal elements" or "NO1–SE3 corridor". Corridors (power transfer corridors) limit the total flow across a group of lines. DC links are named from JAO's virtual hubs, for example "SwePol (SE4–Poland)".
- **How closely it adds up.** For 11 of the 12 zones, the price effects add up to the actual gap within about €1/MWh in every quarter. DK1 differs by up to €14/MWh, as its price also depends on its border with Germany.
- **A negative effect on an expensive zone.** An element can push a zone below the average without changing that zone's own price, by raising other zones' prices and so the average.

## Updating the data

Quarterly: download the new quarter's JAO Core and Nordic data and the latest prices, recalculate hours binding and price effects, rebuild the tool's data file (see `scripts/README.md`), check that the price effects still add up to the price gaps, then commit and push.

## Assumptions and limitations

- **Simple averages.** Prices are not weighted by demand, so the Core average treats small and large countries equally.
- **How closely the effects add up.** From 2023, the price effects of all elements add up to each country's actual gap within about €2/MWh in most quarters. In the second half of 2022 every country differs by the same amount (about €13.6/MWh in Q3 and €5 in Q4). For Poland the difference is often larger, sometimes by a wide margin. The tool shows the difference whenever it is more than €2/MWh.
- **Coverage.** Grid element data runs to 16 November 2026 (Core) and 23 December 2026 (Nordic), while prices run to 25 December 2026, so the latest quarter is incomplete and partly mismatched.
- **Elements listed by grid operator.** Each element is listed under the country of the grid operator that submits it to JAO. A cross-border line often appears twice, once from each operator, because JAO reports it that way.
- **One element at a time.** Price effects show what each binding constraint contributed to the prices that cleared. They do not show what prices would have been if one element had more capacity, because the market would then clear differently.
- **Not Ember analysis.** The tool shows data. It does not present findings or conclusions as Ember's view.

## Disclosure of AI use

> Front-end and data-processing scripts built with AI. Data, method and results curated and verified by humans.

As per Ember's AI use policy, responsibility for the quality and accuracy of the output lies with the author.

Use the same wording in `CREDITS.md` and in the tool's credits block, so the disclosure is visible inside the tool too.

## Contact

Tom Rigter, {{OWNER_EMAIL}}
