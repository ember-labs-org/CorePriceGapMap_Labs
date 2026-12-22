"""Build data/data.json, the one file the Core Price Gap Map reads.

usage:
  python3 build_data.py --prices prices.csv --elements cne_quarters_all.csv \
      --effects cne_price_effect_quarters.csv [--check cne_price_effect_quarters_check.txt] \
      [--map-quarters map_quarters.json] [--countries data/countries.json] [--out data/data.json]

Inputs:
  prices.csv                      result of scripts/prices.sql (country_code, month, price_eur_mwh, hours, last_hour)
  cne_quarters_all.csv            from scripts/cne_quarters_all.py: hours binding and value per element and calendar quarter
  cne_price_effect_quarters.csv   from scripts/cne_price_effect_quarters.py: price effect per element, zone and quarter
  ..._check.txt (optional)        the zone-by-quarter check printed by cne_price_effect_quarters.py
  map_quarters.json (optional)    the DLR in Core map data, used only for each line's rating label (fixed, seasonal, dynamic)
  data/countries.json             country outlines (Natural Earth), kept in this repo
  Nordic (optional, all three together):
  nordic_prices.csv               result of scripts/nordic_prices.sql (zone, month, price_eur_mwh, hours, last_hour)
  nordic_effects.json             from scripts/nordic_price_effects.py
  nordic_zones.json               bidding-zone outlines (Electricity Maps, AGPL-3.0; not kept in this repo, see data/README.md)

Prices: a quarter or year is the simple average of its monthly prices. The Core average is the simple average of the 12 countries.
"""
import argparse, csv, collections as C, json, re

ISO = {'AUT': 'AT', 'BEL': 'BE', 'CZE': 'CZ', 'DEU': 'DE', 'FRA': 'FR', 'HRV': 'HR', 'HUN': 'HU',
       'NLD': 'NL', 'POL': 'PL', 'ROU': 'RO', 'SVN': 'SI', 'SVK': 'SK'}
NAMES = {'AT': 'Austria', 'BE': 'Belgium', 'CZ': 'Czechia', 'DE': 'Germany', 'FR': 'France', 'HR': 'Croatia',
         'HU': 'Hungary', 'NL': 'Netherlands', 'PL': 'Poland', 'RO': 'Romania', 'SI': 'Slovenia', 'SK': 'Slovakia'}
ZONE = {'DE_LU': 'DE'}
KIND = {'line': 'Internal line', 'tie_line': 'Cross-border line', 'pst': 'Phase shifter',
        'transformer': 'Transformer', 'external_constraint': 'Trade limit'}
LABEL = {'SEASONAL': 'Seasonal', 'FIXED': 'Fixed', 'DYNAMIC': 'Dynamic'}

ap = argparse.ArgumentParser()
ap.add_argument('--prices', required=True); ap.add_argument('--elements', required=True)
ap.add_argument('--effects', required=True); ap.add_argument('--check')
ap.add_argument('--map-quarters'); ap.add_argument('--countries', default='data/countries.json')
ap.add_argument('--out', default='data/data.json')
ap.add_argument('--nordic-prices'); ap.add_argument('--nordic-effects'); ap.add_argument('--nordic-zones')
a = ap.parse_args()

# ---- prices: month -> quarter and year (simple averages of months)
mon = C.defaultdict(dict); last = ''
for r in csv.DictReader(open(a.prices)):
    c = ISO.get(r['country_code'])
    if c: mon[c][r['month']] = float(r['price_eur_mwh']); last = max(last, r.get('last_hour') or r['month'])
prices = {}
for c, ms in mon.items():
    g = C.defaultdict(list)
    for m, p in ms.items():
        y, mm = m.split('-'); g[f'{y} Q{(int(mm) - 1) // 3 + 1}'].append(p); g[y].append(p)
    prices[c] = {k: round(sum(v) / len(v), 2) for k, v in g.items()}
periods = sorted(set.intersection(*(set(v) for v in prices.values())))
core = {k: round(sum(prices[c][k] for c in prices) / len(prices), 2) for k in periods}

# ---- rating labels for mapped lines (optional)
labels = {}
if a.map_quarters:
    for r in json.load(open(a.map_quarters))['rows']:
        labels[(r['key'], r['quarter'].replace(' ', ''))] = LABEL.get(r.get('label'))

def pretty(name):
    """JAO names made readable: RTE's 'L 400kV N0 2 CREYS-ST-VULBAS-OUEST' becomes 'Creys – Saint-Vulbas 2'."""
    m = re.match(r'L \d+ ?kV N0 (\d) (.+)$', name)
    if m:
        body = re.sub(r'-(POSTE|OUEST|EST)$', '', re.sub(r'\s*[–-]\s*', '-', m.group(2)))
        body = re.sub(r'\bST-', 'SAINT-', body)
        a, _, b = body.partition('-') if not body.startswith('SAINT-') else ('SAINT-' + body[6:].partition('-')[0], '', body[6:].partition('-')[2])
        return f"{a.title()} – {b.title()} {m.group(1)}".replace('Genissiat', 'Génissiat')
    name = re.sub(r'^\d+ ?kV ', '', name)
    return re.sub(r'\s+-\s+', ' – ', name).strip()

def border(eic, etype):
    m = re.match(r'10T-([A-Z]{2})-([A-Z]{2})-', eic or '')
    return f'{m.group(1)}–{m.group(2)}' if etype == 'tie_line' and m and m.group(1) != m.group(2) else ''

# ---- elements: hours per quarter
els = {}
for r in csv.DictReader(open(a.elements)):
    if r['country'] not in NAMES: continue
    k = (r['tso'], r['eic'], r['name'])
    e = els.setdefault(k, {'c': r['country'], 'n': pretty(r['name']), 'raw': r['name'], 'kind': KIND[r['element_type']],
                           'loc': border(r['eic'], r['element_type']), 'q': {}, 'mk': r['map_key']})
    h = float(r['hours_binding'])
    if h > 0:
        e['q'][r['quarter']] = [round(h, 2), round(float(r['value_eur_per_mw']) / 1000, 2),
                                labels.get((r['map_key'], r['quarter'])) if r['map_key'] else None]

# ---- price effects per zone and quarter
for r in csv.DictReader(open(a.effects)):
    e = els.get((r['tso'], r['eic'], r['name']))
    if not e: continue
    z = ZONE.get(r['zone'], r['zone'])
    e.setdefault('e', {}).setdefault(z, {})[r['quarter']] = round(float(r['effect_eur_mwh']), 3)

lines = [{k: v for k, v in e.items() if k != 'mk'} for e in els.values() if e['q'] or e.get('e')]

# ---- optional check (gap and sum of effects per zone and quarter)
check = {}
if a.check:
    for line in open(a.check):
        p = line.split()
        if len(p) >= 5 and (p[0] in NAMES or p[0] in ZONE) and 'Q' in p[1]:
            check.setdefault(ZONE.get(p[0], p[0]), {})[p[1]] = [float(p[2]), float(p[3])]

out = {'prices': prices, 'core': core, 'periods': periods, 'last': last, 'names': NAMES,
       'lines': lines, 'check': check, 'shapes': json.load(open(a.countries))}

# ---- Nordic region (optional)
if a.nordic_prices and a.nordic_effects and a.nordic_zones:
    nm = C.defaultdict(dict); nlast = ''
    for r in csv.DictReader(open(a.nordic_prices)):
        if r['month'] >= '2024-11': nm[r['zone']][r['month']] = float(r['price_eur_mwh']); nlast = max(nlast, r.get('last_hour') or r['month'])
    npr = {}
    for z, ms in nm.items():
        g = C.defaultdict(list)
        for m, p in ms.items():
            y, mm = m.split('-'); g[f'{y} Q{(int(mm) - 1) // 3 + 1}'].append(p); g[y].append(p)
        npr[z] = {k: round(sum(v) / len(v), 2) for k, v in g.items()}
    nper = sorted(set.intersection(*(set(v) for v in npr.values())))
    ef = json.load(open(a.nordic_effects))
    out['nordic'] = {'prices': npr, 'core': {k: round(sum(npr[z][k] for z in npr) / len(npr), 2) for k in nper}, 'periods': nper, 'last': nlast,
        'names': {'DK1': 'DK1 (West Denmark)', 'DK2': 'DK2 (East Denmark)', 'FI': 'Finland', 'NO1': 'NO1 (East Norway)', 'NO2': 'NO2 (South Norway)',
                  'NO3': 'NO3 (Central Norway)', 'NO4': 'NO4 (North Norway)', 'NO5': 'NO5 (West Norway)', 'SE1': 'SE1 (North Sweden)',
                  'SE2': 'SE2 (North-central Sweden)', 'SE3': 'SE3 (South-central Sweden)', 'SE4': 'SE4 (South Sweden)'},
        'cnames': {'SE': 'Sweden', 'NO': 'Norway', 'DK': 'Denmark', 'FI': 'Finland'}, 'lines': ef['lines'], 'shapes': json.load(open(a.nordic_zones)),
        'centres': {'SE4': [14.0, 56.2], 'SE3': [15.3, 59.64], 'SE2': [15.83, 63.54], 'SE1': [19.86, 66.7], 'DK1': [9.23, 56.26], 'DK2': [12.0, 55.45],
                    'FI': [27.52, 64.94], 'NO1': [10.9, 60.7], 'NO2': [7.9, 58.9], 'NO3': [10.32, 62.92], 'NO4': [15.84, 67.55], 'NO5': [6.9, 61.2]}}
    print(f"Nordic: {len(ef['lines'])} elements, prices to {nlast}")

json.dump(out, open(a.out, 'w'), separators=(',', ':'))
print(f'{len(lines)} elements, {len(periods)} periods, prices to {last} -> {a.out}')
