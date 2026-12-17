"""Every Core CNE that bound in day-ahead, per calendar quarter, Q3 2022 to the latest quarter in the data (Q4 2026, to 16 Nov).
All element types: lines, tie-lines, PSTs, transformers and external constraints, on the map or not.

usage: python3 -I cne_quarters_all.py <repo dir> <Static Grid Model External.xlsx> <out.csv>
Inputs:
  data/01_jao_core_binding_constraints_v2_*.csv.gz   JAO activeFbConstraints, every binding row (cleaned, nothing removed)
  data/03_jao_core_full_cnec_list_*.csv.gz           JAO finalComputation, full CNE list for one hour (elementType)
  JAO Core Static Grid Model, release 9 workbook      sheets Lines / Tielines / Transformers (EIC -> type), for elements not in 03
  dashboard/data/map_quarters.json                    only to flag which elements are on the map (map_key)

Definitions are those of map_quarters.py, so lines on the map match it exactly:
  element key  = TSO as JAO writes it, upper case without spaces | cnecEic   (map key)
  hours        = every binding row counts its period length: 1 h until 30 Sep 2025 21:00 UTC, 0.25 h from 30 Sep 2025 22:00 UTC.
                 Rows are not de-duplicated: if an element binds under two contingencies (or both directions) in the same period,
                 both rows count, as in map_quarters.py (this happens in 1.4% of element-periods).
  value        = sum of shadow price x hours (EUR per MW).
  quarter      = calendar quarter of the UTC timestamp.
External constraints have no EIC; they are keyed by TSO and constraint name (e.g. BE_AL_import). ALEGrO rows that JAO publishes
without a TSO are assigned to Amprion, as in the cleaning script (01e_cleaning_script.py).
element_type: JAO elementType from the full CNE list; else the Static Grid Model sheet; else from the name/EIC:
  'PST' in the name -> PST; 'Trafo'/'transformer' -> transformer; EIC 10T-<A>-<B>- with two different countries -> tie-line; same substation at both ends (ignoring trailing numbers and one-letter codes) -> transformer;
  otherwise line.
Output: one row per element and quarter, zero rows included for quarters in which the element did not bind.
"""
import csv, gzip, glob, json, re, sys, collections as C
import openpyxl

R, SGM, OUT = sys.argv[1:4]
def q(t): return f"{t[:4]}Q{(int(t[5:7]) - 1) // 3 + 1}"
COUNTRY = {'DE_LU': 'DE'}

# element types
f3 = {}
for x in csv.DictReader(gzip.open(glob.glob(R + '/data/03_jao_core_full_cnec_list_*.csv.gz')[0], 'rt')):
    if x['elementType']: f3[x['cneEic'].strip()] = x['elementType']
sg = {}
wb = openpyxl.load_workbook(SGM, read_only=True)
for sheet, ty in (('Lines', 'Line'), ('Tielines', 'TieLine'), ('Transformers', 'Transformer')):
    it = wb[sheet].iter_rows(values_only=True); h = next(it)
    while 'EIC_Code' not in [str(c).strip() if c else c for c in h]: h = next(it)
    i = [str(c).strip() if c else c for c in h].index('EIC_Code')
    for r in it:
        if r[i]: sg.setdefault(str(r[i]).strip(), ty)
TYPE = {'Line': 'line', 'TieLine': 'tie_line', 'Transformer': 'transformer', 'PST': 'pst'}
def etype(cls, eic, name):
    if cls != 'physical': return 'external_constraint', 'class'
    if eic in f3: return TYPE[f3[eic]], 'jao_cne_list'
    if eic in sg: return TYPE[sg[eic]], 'static_grid_model'
    if 'PST' in name.upper(): return 'pst', 'name'
    if re.search(r'\btrafo\b|\btransformer\b', name, re.I): return 'transformer', 'name'
    m = re.match(r'10T-([A-Z]{2})-([A-Z]{2})-', eic)
    if m and m.group(1) != m.group(2): return 'tie_line', 'name'
    ends = [re.sub(r'(\s+(\d\S*|[A-Z]))+$', '', p.strip()).lower() for p in re.split(r'\s*-\s*', name)[:2]]
    if len(ends) == 2 and ends[0] and ends[0] == ends[1]: return 'transformer', 'name'
    return 'line', 'name'

mq = json.load(open(R + '/dashboard/data/map_quarters.json')); MAP = {r['key'] for r in mq['rows']}

E, B = {}, C.defaultdict(C.Counter); qs = set()
for x in csv.DictReader(gzip.open(glob.glob(R + '/data/01_jao_core_binding_constraints_v2_*.csv.gz')[0], 'rt')):
    t = x['dateTimeUtc']
    if t < '2022-07-01': continue
    eic = x['cnecEic'].strip(); cls = x['element_class']
    mkey = x['tso_raw'].upper().replace(' ', '') + '|' + eic
    k = (x['tso'], eic) if eic else (x['tso'], '#' + x['element_name'])
    if k not in E:
        ty, src = etype(cls, eic, x['element_name'])
        E[k] = dict(tso=x['tso'], eic=eic, name=x['element_name'], element_type=ty, type_source=src,
                    country=COUNTRY.get(x['tso_zone'], x['tso_zone']), map_key=set())
    if eic and mkey in MAP: E[k]['map_key'].add(mkey)
    hh = 0.25 if t >= '2025-09-30T22:00' else 1.0; sp = float(x['shadowPrice'] or 0)
    b = B[(k, q(t))]; b['h'] += hh; b['v'] += sp * hh; qs.add(q(t))
Q = sorted(qs)

with open(OUT, 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['tso', 'eic', 'name', 'element_type', 'country', 'quarter', 'hours_binding', 'value_eur_per_mw', 'map_key'])
    for k, e in sorted(E.items(), key=lambda kv: (kv[1]['country'], kv[1]['tso'], kv[1]['name'])):
        mk = ';'.join(sorted(e['map_key']))
        for qq in Q:
            b = B.get((k, qq), {})
            w.writerow([e['tso'], e['eic'], e['name'], e['element_type'], e['country'], qq, round(b.get('h', 0), 2), round(b.get('v', 0)), mk])

print('elements', len(E), 'quarters', Q[0], '-', Q[-1], 'rows', len(E) * len(Q))
print('types', C.Counter(e['element_type'] for e in E.values()))
print('type source', C.Counter(e['type_source'] for e in E.values()))
print('inferred from name', sorted((e['element_type'], e['tso'], e['name']) for e in E.values() if e['type_source'] == 'name'))
print('on map', sum(1 for e in E.values() if e['map_key']), '| elements with >1 map key', sum(1 for e in E.values() if len(e['map_key']) > 1))
