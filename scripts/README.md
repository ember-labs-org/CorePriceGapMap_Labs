# Scripts

Put any scripts that fetch or process data here, with a line below on what each one does and how to run it.

If a script needs a login or API key, read it from an environment variable or GitHub secret. Never write it into the script.

Automated collection must follow the datasets section of Ember's AI policy: use APIs designed for automation, never automate a username and password login, never use proxies for government sites, and never get around captchas or geo-restrictions.

| Script | What it does | How to run it |
| :-- | :-- | :-- |
| `prices.sql` | Monthly average day-ahead price per Core country, from Ember's internal BigQuery price data | Run in BigQuery (project `emb-prod-376511`) and save the result as `prices.csv` |
| `cne_quarters_all.py` | Hours binding and value per MW for every Core grid element, per calendar quarter, from JAO active constraints | `python3 -I cne_quarters_all.py <DLR in Core repo dir> <Static Grid Model workbook> cne_quarters_all.csv` (needs the DLR in Core pipeline's cleaned JAO files) |
| `cne_price_effect_quarters.py` | Each element's effect on each Core country's price relative to the Core average, per calendar quarter, plus a check that the effects add up to the actual gaps | `python3 -I cne_price_effect_quarters.py <DLR in Core repo dir> <workdir with hist/full3 and hist/alpha> cne_price_effect_quarters.csv` (needs the raw JAO files with zone PTDFs) |
| `build_data.py` | Combines prices, hours and price effects into `data/data.json`, the one file the tool reads | `python3 -I scripts/build_data.py --prices prices.csv --elements cne_quarters_all.csv --effects cne_price_effect_quarters.csv --check cne_price_effect_quarters_check.txt --map-quarters map_quarters.json` |

The two `cne_*` scripts come from the DLR in Core analysis and read its input files, which are not in this repo.
