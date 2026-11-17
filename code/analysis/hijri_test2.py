"""Year-over-year specification: does adding Hijri exposure to a lag-52 baseline help?
y_t - y_{t-52} = g + b * (x_t - x_{t-52}).  Usage: python3 -I hijri_test2.py <csv>"""
import sys, numpy as np, pandas as pd
from hijridate import Gregorian
df = pd.read_csv(sys.argv[1], parse_dates=["d"])
def wf(start):
    ram=last10=fitr=adha=sal=0
    for i in range(7):
        dt=start+pd.Timedelta(days=i); h=Gregorian(dt.year,dt.month,dt.day).to_hijri()
        if h.month==9:
            ram+=1; last10+= h.day>=20
        fitr+= (h.month==10 and h.day<=5); adha+= (h.month==12 and 8<=h.day<=13); sal|= dt.day==27
    return ram/7,last10/7,fitr/7,adha/7,int(sal)
F=np.array([wf(d) for d in df.d]); cols=["ram","last10","fitr","adha","sal"]
for i,c in enumerate(cols): df[c]=F[:,i]
df["sal_next"]=df.sal.shift(1).fillna(0); df["y"]=np.log(df.v)
allc=cols+["sal_next"]
D=df[["y"]+allc].diff(52); D["d"]=df.d
D["event"]=((df.ram>0)|(df.fitr>0)|(df.adha>0)|(df.ram.shift(52)>0)|(df.fitr.shift(52)>0)|(df.adha.shift(52)>0)).astype(int)
D=D.dropna()
def fp(tr,te,c):
    X=np.column_stack([np.ones(len(tr))]+[tr[k] for k in c]); b,*_=np.linalg.lstsq(X,tr.y.values,rcond=None)
    Xt=np.column_stack([np.ones(len(te))]+[te[k] for k in c]); return te.y.values-Xt@b, np.std(tr.y.values-X@b)
out=[]
for cut in ["2022-07-03","2023-07-02","2024-07-07"]:
    c=pd.Timestamp(cut); tr=D[D.d<c]; te=D[(D.d>=c)&(D.d<c+pd.Timedelta(weeks=52))].copy()
    te["e0"],s0=fp(tr,te,[]); te["e1"],s1=fp(tr,te,["sal","sal_next"]); te["e2"],s2=fp(tr,te,allc)
    for k,s in (("0",s0),("1",s1),("2",s2)): te["fa"+k]=(te["e"+k]<-2*s).astype(int)
    te["cut"]=cut; out.append(te); print(cut,"train n",len(tr),"test n",len(te))
R=pd.concat(out); ape=lambda e:(np.exp(np.abs(e))-1)*100
def s(g,l): print(f"{l:22s} n={len(g):3d} MAPE lag52={ape(g.e0).mean():5.1f} +salary={ape(g.e1).mean():5.1f} +salary+Hijri={ape(g.e2).mean():5.1f} | false-decline alerts {int(g.fa0.sum())}/{int(g.fa1.sum())}/{int(g.fa2.sum())}")
s(R,"all weeks"); s(R[R.event==1],"Hijri-affected weeks"); s(R[R.event==0],"other weeks")
for cut,g in R.groupby("cut"): s(g,"year from "+cut)
rng=np.random.default_rng(1)
for lab,g in (("all",R),("Hijri-affected",R[R.event==1])):
    d=(np.abs(g.e1)-np.abs(g.e2)).values; bs=[rng.choice(d,len(d)).mean() for _ in range(5000)]
    print(f"{lab}: mean |err salary-only|-|err +Hijri| = {d.mean():.4f} log pts, 95% CI [{np.percentile(bs,2.5):.4f},{np.percentile(bs,97.5):.4f}]")
print("\nFixed materiality threshold: weeks where actual is below expected by more than X%")
for thr in (0.10,0.15,0.20):
    f=lambda e,g: int((g[e]<np.log(1-thr)).sum())
    print(f"  >{int(thr*100)}% below expected: lag52={f('e0',R)} +salary={f('e1',R)} +salary+Hijri={f('e2',R)}  (of {len(R)} weeks; in Hijri-affected weeks: {f('e0',R[R.event==1])}/{f('e1',R[R.event==1])}/{f('e2',R[R.event==1])})")
