"""Price effect and hours binding per Nordic grid element, per calendar quarter, from JAO's Nordic day-ahead flow-based results.

usage: python3 -I nordic_price_effects.py <binding constraints with PTDFs .csv.gz> <out.json>

Input: JAO Nordic fbDomainShadowPrice rows with a shadow price (one row per binding constraint and time unit),
with zone PTDFs (ptdf_DK1 ... ptdf_SE4). Output: elements with hours binding per quarter and their price effect
on each of the 12 Nordic bidding zones, relative to the simple Nordic average, in EUR/MWh.

effect = -shadow price x (PTDF of zone - average PTDF of the 12 zones), averaged over every time unit of a month
(zero when not binding), and a quarter is the simple average of its months. Time units are 1 hour until
30 September 2025 and 15 minutes after. JAO publishes most Nordic elements under codes rather than names, so
unnamed elements are grouped by grid operator and bidding zone(s); DC links are named from JAO's virtual hubs.
Nordic flow-based started on 29 October 2024; the output starts in November 2024.
"""
import sys
import json, pandas as pd, numpy as np, collections as C
Z=['DK1','DK2','FI','NO1','NO2','NO3','NO4','NO5','SE1','SE2','SE3','SE4']
TSO={'SVK':'Svenska kraftnät','STATNETT':'Statnett','ENERGINET':'Energinet','FINGRID':'Fingrid'}
d=pd.read_csv(sys.argv[1],low_memory=False)
d['t']=pd.to_datetime(d['dateTimeUtc'])
cut=pd.Timestamp('2025-09-30T22:00:00Z')
d['dur']=np.where(d['t']<cut,1.0,0.25)
d=d[d['t']>=pd.Timestamp('2024-11-01T00:00:00Z')]
P=d[['ptdf_'+z for z in Z]].to_numpy(float); m=P.mean(1,keepdims=True)
E=-d['shadowPrice'].to_numpy(float)[:,None]*(P-m)  # effect per zone, €/MWh
d['month']=d['t'].dt.strftime('%Y-%m')
# element label (aggregate anonymous elements)
HUB={'DK1_CO':'COBRA cable (DK1–NL)','DK1_DE':'DK1–Germany border','DK1_KS':'Konti-Skan (DK1–SE3)','DK1_SB':'Great Belt link (DK1–DK2)','DK1_SK':'Skagerrak (DK1–NO2)',
 'DK2_KO':'Kontek (DK2–Germany)','DK2_SB':'Great Belt link (DK2–DK1)','FI_EL':'Estlink (FI–Estonia)','FI_FS':'Fenno-Skan (FI–SE3)','NO2_ND':'NordLink (NO2–Germany)',
 'NO2_NK':'North Sea Link (NO2–UK)','NO2_SK':'Skagerrak (NO2–DK1)','SE3_FS':'Fenno-Skan (SE3–FI)','SE3_KS':'Konti-Skan (SE3–DK1)','SE3_SWL':'South West Link (SE3–SE4)',
 'SE4_BC':'Baltic Cable (SE4–Germany)','SE4_NB':'NordBalt (SE4–Lithuania)','SE4_SP':'SwePol (SE4–Poland)','SE4_SWL':'South West Link (SE4–SE3)'}
def lab(r):
    a,b=str(r.biddingZoneFrom),str(r.biddingZoneTo)
    base=lambda x:x.split('_')[0]
    hub=HUB.get(b) or HUB.get(a)
    if r.cnecType=='ALLOCATION_CONSTRAINT': return ('ext',(hub+' trade limit') if hub else (f'{a}–{b} trade limit' if a!=b else f'{a} trade limit'),r.tso)
    sf,st=r.substationFrom,r.substationTo
    if isinstance(sf,str) and sf.strip() and isinstance(st,str) and st.strip(): return ('named',f'{sf.strip()} – {st.strip()}',r.tso)
    if r.cneType=='PTC':
        if hub: return ('hvdc',hub,r.tso)
        if a==b: return ('ptc',f'{a} internal corridor',r.tso)
        p='–'.join(sorted([a,b])); return ('ptc',f'{p} corridor',r.tso)
    if hub: return ('hvdc',hub,r.tso)
    if base(a)!=base(b) or a!=b: return ('xb',f'{a}–{b} elements',r.tso)
    return ('int',f'{a} internal elements',r.tso)
L=[lab(r) for r in d[['cnecType','cneType','biddingZoneFrom','biddingZoneTo','substationFrom','substationTo','tso']].itertuples()]
d['kind']=[x[0] for x in L]; d['name']=[x[1] for x in L]
d['nel']=d['cneName']
# hours in month covered (denominator): month hours, clipped to data range
tmin,tmax=pd.Timestamp('2024-11-01T00:00:00Z'),d['t'].max()+pd.Timedelta(minutes=15)
def mhours(mo):
    s=pd.Timestamp(mo+'-01T00:00:00Z'); e=(s+pd.offsets.MonthBegin(1))
    return (min(e,tmax)-max(s,tmin)).total_seconds()/3600
months=sorted(d['month'].unique()); MH={mo:mhours(mo) for mo in months}
# per element-group per month: effect per zone, hours binding (sum dur over distinct timestamps per element? count rows like Core)
g=d.groupby(['kind','name','tso','month'])
eff=pd.DataFrame(E*d['dur'].to_numpy()[:,None],columns=Z,index=d.index)
eff[['kind','name','tso','month']]=d[['kind','name','tso','month']]
es=eff.groupby(['kind','name','tso','month'])[Z].sum()
for mo in months: es.loc[es.index.get_level_values('month')==mo]/=MH[mo]
hrs=d.drop_duplicates(['kind','name','tso','t']).groupby(['kind','name','tso','month'])['dur'].sum()
nel=d.groupby(['kind','name','tso'])['nel'].nunique()
# months -> quarters (simple average of months; missing month = 0)
def q(mo): y,m=mo.split('-'); return f'{y}Q{(int(m)-1)//3+1}'
qm=C.defaultdict(list)
for mo in months: qm[q(mo)].append(mo)
KIND={'ext':'Trade limit','named':'Internal line','ptc':'Cross-zone corridor','hvdc':'DC link','xb':'Cross-zone line','int':'Internal line'}
lines=[]
for (k,n,t),grp in es.groupby(level=[0,1,2]):
    e={z:{} for z in Z}; qh={}
    gm={idx[3]:row for idx,row in grp.iterrows()}
    for qq,ms in qm.items():
        for z in Z:
            v=sum(gm[mo][z] if mo in gm else 0 for mo in ms)/len(ms)
            if abs(v)>=0.01: e[z][qq]=round(v,3)
        h=sum(hrs.get((k,n,t,mo),0) for mo in ms)
        if h>0: qh[qq]=[round(h,2),0,None]
    e={z:v for z,v in e.items() if v}
    if not e and not qh: continue
    ne=int(nel[(k,n,t)])
    disp=n
    kind=KIND[k] if not (k=='named' and n.count('–')==0) else 'Internal line'
    cz=n.split('–')[0].split(' ')[0][:2] if k!='named' else {'ENERGINET':'DK','SVK':'SE','STATNETT':'NO','FINGRID':'FI'}[t]
    lines.append({'c':{'ENERGINET':'DK','SVK':'SE','STATNETT':'NO','FINGRID':'FI'}[t],'op':TSO[t],'n':disp,'raw':n,'kind':kind,'loc':'','q':qh,'e':e})
# sum of effects per zone & quarter for check
S=C.defaultdict(float)
for l in lines:
    for z,qs in l['e'].items():
        for qq,v in qs.items(): S[(z,qq)]+=v
json.dump({'lines':lines,'sum':{f'{z} {qq}':round(v,2) for (z,qq),v in S.items()},'quarters':sorted(qm),'months':months,'last':str(d['t'].max())},open(sys.argv[2],'w'),separators=(',',':'))
print(len(lines), C.Counter(l['kind'] for l in lines), sorted(qm))
