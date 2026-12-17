# Data sources

One entry per file in this folder.

| File | Source (with link) | Licence | Date downloaded or updated | Notes |
| :-- | :-- | :-- | :-- | :-- |
| `countries.json` | [Natural Earth](https://www.naturalearthdata.com/) country boundaries | Public domain | — | Outlines for the map |
| `data.json` | Built by `scripts/build_data.py` from ENTSO-E day-ahead prices (via Ember's price data) and JAO Core flow-based results | To be confirmed | Not published yet | **Not in the repo yet.** The repo is public, so this file is added only once Ember's data team has cleared the price data and JAO's terms allow republishing. It is listed in `.gitignore` until then. |

Prefer pre-built files over fetching data live when the page loads: they are faster and more reliable.
