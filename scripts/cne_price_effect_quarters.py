"""Price effect of every binding Core CNE on each Core bidding zone, relative to the simple Core average, per calendar quarter.

usage: python3 -I cne_price_effect_quarters.py <repo dir> <workdir with hist/full3 and hist/alpha> <out.csv>
Inputs:
  <workdir>/hist/full3/*.json   JAO activeFbConstraints with zone PTDFs (hub_*), rows with shadow price > 0 (scripts/afc_full3.py).
                                The cleaned file data/01_…csv.gz has no zone PTDFs, so the raw files are needed.
  <workdir>/hist/alpha/*.json   JAO Core alpha factor per market time unit (published from 27 March 2023; working_inputs/jao_alpha_factor.tar.gz)
  out/cne_quarters_all.csv      keys, names, element type, country and map_key (same elements and spelling)
  data/01b_lookup_tso.csv       JAO TSO spelling -> TSO code, as in the cleaning script
  data/07_entsoe_day_ahead_prices_*.csv.gz   ENTSO-E day-ahead prices, for the check only

Method, per binding row k (element x contingency x direction) in market time unit t, and zone z of the 12 Core zones:
  effect_k,z,t = -(SP_k,t / alpha_t) x (PTDF_z,k - mean of PTDF over the 12 Core zones)
  positive = the element raises z's price above the simple Core average. In flow-based market coupling the zone prices satisfy
  P_z = lambda - sum_k mu_k PTDF_z,k, with mu_k = SP_k / alpha (JAO publishes shadow prices scaled by alpha), so
  P_z - mean_z P = sum_k effect_k,z. Where JAO publishes no alpha (before 27 March 2023, or alpha < 0.05) it is estimated per time unit
  from the price gaps to DE_LU of the zones other than AT, DE_LU and PL (least squares, clipped to 0.05-1), as in
  price_impact/price_footprint_script.py; 1 if prices are missing.
  Rows of the same element under different contingencies or directions in the same time unit are separate constraints and are added.
Averaging: per element and calendar month (UTC), sum of effect x duration (1 h until 30 Sep 2025 21:00 UTC, 0.25 h after) divided by
  the hours of that month covered by the data (0 when not binding). Quarter = simple average of its months. Data: 1 Jul 2022 - 16 Nov 2026 (hist/full3 from scripts/afc_dates.txt),
  so Q4 2026 = average of October and 1-16 November 2026.
Element keys follow cne_quarters_all.csv: physical elements by (TSO code, EIC), external constraints by (TSO code, constraint name);
  ALEGrO rows without a TSO go to Elia (BE_AL_*) or Amprion (DE_AL_*).
Output rows with |effect| >= 0.01 EUR/MWh.
Check: per zone and quarter, sum of effects over all elements vs (zone's quarterly price - simple Core average), where the quarterly price
  is the simple average of monthly duration-weighted day-ahead prices over the same hours; residual > 2 EUR/MWh flagged.
"""
import csv, gzip, glob, json, sys, datetime as dt, collections as C

R, W, OUT = sys.argv[1:4]
Z = ['AT', 'BE', 'CZ', 'DE_LU', 'FR', 'HR', 'HU', 'NL', 'PL', 'RO', 'SI', 'SK']
HUB = {z: 'hub_' + ('DE' if z == 'DE_LU' else z) for z in Z}
T0, T1 = dt.datetime(2022, 7, 1), dt.datetime(2026, 11, 17)          # data span [T0, T1), UTC
CUT = '2025-09-30T22:00'
def month(t): return t[:7]
def quarter(m): return f"{m[:4]}Q{(int(m[5:7]) - 1) // 3 + 1}"
# hours of each month inside the data span
MH = C.Counter(); d = T0
while d < T1: MH[d.strftime('%Y-%m')] += 1; d += dt.timedelta(hours=1)
MONTHS = sorted(MH); QM = C.defaultdict(list)
for m in MONTHS: QM[quarter(m)].append(m)

TSO = {r['tso_raw']: r['tso'] for r in csv.DictReader(open(R + '/data/01b_lookup_tso.csv')) if not r['tso_raw'].startswith('(')}
ELEM = {}
for r in csv.DictReader(open(R + '/out/cne_quarters_all.csv')):
    k = (r['tso'], r['eic'] or '#' + r['name'])
    if k not in ELEM: ELEM[k] = {c: r[c] for c in ('tso', 'eic', 'name', 'element_type', 'country', 'map_key')}
AL = {t: a for f in glob.glob(W + '/hist/alpha/*.json') for t, a in json.load(open(f))}

# prices (used to estimate alpha where JAO publishes none, and for the check): hourly before CUT (60-min rows; a zone with only 15-min rows is averaged to the hour),
# 15-min from CUT (15-min rows; a 60-min row fills its four quarters where no 15-min row exists)
h60, h15, q15, q60 = {}, C.defaultdict(list), {}, {}
for r in csv.DictReader(gzip.open(glob.glob(R + '/data/07_entsoe_day_ahead_prices_*.csv.gz')[0], 'rt')):
    z, s, res = r['zone'], r['start_utc'], int(r['resolution_minutes'])
    if z not in Z or not ('2022-07-01' <= s < '2026-11-17') or r['price_eur_mwh'] == '': continue
    v = float(r['price_eur_mwh'])
    if s < CUT: (h60.__setitem__((z, s), v) if res == 60 else h15[(z, s[:14] + '00')].append(v))
    else: (q15.__setitem__((z, s), v) if res == 15 else q60.__setitem__((z, s), v))
pm = C.defaultdict(lambda: [0.0, 0.0]); PT = {}
def add(z, s, v, h): a = pm[(z, s[:7])]; a[0] += v * h; a[1] += h; PT[(z, s)] = v
for (z, s), v in h60.items(): add(z, s, v, 1.0)
for (z, s), vs in h15.items():
    if (z, s) not in h60: add(z, s, sum(vs) / len(vs), 1.0)
for (z, s), v in q15.items(): add(z, s, v, 0.25)
for (z, s), v in q60.items():
    for mm in ('00', '15', '30', '45'):
        if (z, s[:14] + mm) not in q15: add(z, s[:14] + mm, v, 0.25)
mp = {k: v[0] / v[1] for k, v in pm.items() if v[1] > 0}

S = C.defaultdict(float)      # (element key, month, zone) -> sum effect x hours
miss = C.Counter(); n_rows = 0; n_alpha1 = 0; n_est = 0
ROWS = C.defaultdict(list)                                     # t -> [(element key, SP, PTDFs)]
for f in sorted(glob.glob(W + '/hist/full3/*.json')):
    d = json.load(open(f)); ix = {c: i for i, c in enumerate(d['cols'])}
    for x in d['rows']:
        t = x[ix['dateTimeUtc']]
        if not ('2022-07-01' <= t < '2026-11-17'): continue
        sp = x[ix['shadowPrice']] or 0
        if sp <= 0: continue
        eic = (x[ix['cnecEic']] or '').strip(); raw = x[ix['tso']] or ''
        name = (x[ix['cnecName']] or '').strip().removeprefix('External Constraint ')
        if raw in TSO: tso = TSO[raw]
        elif not raw and name.startswith('BE_AL'): tso = 'ELIA'
        elif not raw and name.startswith('DE_AL'): tso = 'AMPRION'
        else: tso = raw.upper() or 'UNKNOWN'
        k = (tso, eic or '#' + name)
        if k not in ELEM: miss[k] += 1; continue
        ROWS[t].append((k, sp, {z: (x[ix[HUB[z]]] or 0) if HUB[z] in ix else 0 for z in Z}))
EST = ('AT', 'DE_LU', 'PL')                                    # zones left out of the alpha estimate, as in price_footprint_script.py
for t, rows in ROWS.items():
    a = AL.get(t); h = 0.25 if t >= CUT else 1.0; m = month(t)
    if a is None or a < 0.05:
        pr = {z: PT.get((z, t[:16])) for z in Z}
        num = den = 0.0
        if all(v is not None for v in pr.values()):
            for z in Z:
                if z in EST: continue
                gx = sum((p['DE_LU'] - p[z]) * sp for _, sp, p in rows); gy = pr[z] - pr['DE_LU']
                num += gx * gx; den += gx * gy
        if den > 1e-9 and num > 1e-9: a = min(1.0, max(0.05, num / den)); n_est += 1
        else: a = 1.0; n_alpha1 += 1
    for k, sp, p in rows:
        mu = sp / a; pm_ = sum(p.values()) / len(Z)
        for z in Z: S[(k, m, z)] += -mu * (p[z] - pm_) * h
        n_rows += 1

# element x zone x quarter
E = C.defaultdict(float)
for (k, m, z), v in S.items(): E[(k, quarter(m), z)] += (v / MH[m]) / len(QM[quarter(m)])
with open(OUT, 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['tso', 'eic', 'name', 'element_type', 'country', 'map_key', 'quarter', 'zone', 'effect_eur_mwh']); n_out = 0
    for (k, q, z), v in sorted(E.items(), key=lambda kv: (kv[0][1], kv[0][2], -abs(kv[1]))):
        if abs(v) < 0.01: continue
        e = ELEM[k]; w.writerow([e['tso'], e['eic'], e['name'], e['element_type'], e['country'], e['map_key'], q, z, round(v, 3)]); n_out += 1

QS = sorted(QM)
print(f'binding rows used {n_rows:,}; time units with alpha estimated {n_est:,}, alpha taken as 1 {n_alpha1:,}; rows not matched to cne_quarters_all: {sum(miss.values())} {dict(list(miss.items())[:5])}')
print(f'output rows {n_out:,} -> {OUT}')
print('\nzone  quarter  price-Core gap  sum of effects  residual  (EUR/MWh; * = |residual| > 2)')
tot = C.defaultdict(float)
for (k, q, z), v in E.items(): tot[(z, q)] += v
flag = 0
for q in QS:
    qp = {z: sum(mp[(z, m)] for m in QM[q]) / len(QM[q]) for z in Z if all((z, m) in mp for m in QM[q])}
    if len(qp) < len(Z): print(q, 'prices missing for', [z for z in Z if z not in qp]); continue
    core = sum(qp.values()) / len(Z)
    for z in Z:
        gap = qp[z] - core; s = tot[(z, q)]; res = gap - s; f = abs(res) > 2; flag += f
        print(f'{z:6}{q}  {gap:9.2f}  {s:9.2f}  {res:8.2f}{"  *" if f else ""}')
print('\nflagged', flag, 'of', len(QS) * len(Z))
