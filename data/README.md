# Data sources

One entry per file in this folder.

| File | Source (with link) | Licence | Date downloaded or updated | Notes |
| :-- | :-- | :-- | :-- | :-- |
| `countries.json` | [Natural Earth](https://www.naturalearthdata.com/) country boundaries | Public domain | — | Outlines for the map |
| `data.json` | Built by `scripts/build_data.py` from Ember's European Wholesale Electricity Price Data and JAO Core flow-based results | Prices: Ember data. JAO: permission requested | Not published yet | **Not in the repo yet.** The repo is public, so this file is added only once JAO has given permission. It is listed in `.gitignore` until then. |

Prefer pre-built files over fetching data live when the page loads: they are faster and more reliable.
