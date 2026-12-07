"""Pre-seal audit statistics for E2-V2 validation: READ-ONLY. Loads the stored validation_v2 vectors and result, reproduces decide() with its fixed RNG, and adds descriptive per-cell and cluster-level figures.
It never loads a model, never scores anything and never runs validate. SYNTHETIC DATA ONLY.
  python -m eval.s2_v2_preseal_audit
"""
import pickle, json, numpy as np, pandas as pd
from eval import s2_v2_validate as V
from eval import s2_select as SEL
R="data/processed/analysis_results/stage2/validation_v2/"
vec=pickle.load(open(R+"validation_v2_vectors.pkl","rb"))
rep=json.load(open(R+"validation_v2.json",encoding="utf-8"))
# 1 reproduce decide() from stored vectors (no model scoring, no new evaluation)
cen={b:{k:{"central":v["central"]} for k,v in vec[b].items()} for b in V.BANKS}
d=V.decide(cen)
print("REPRODUCED == STORED decision:", json.dumps(d,sort_keys=True,default=float)==json.dumps(rep["decision"],sort_keys=True,default=float))
print("rules",d["rules"])
# 2 per bank, per seed cells
rows=[]
for b in V.BANKS:
    s0,v2,ab=(vec[b][k]["central"] for k in ("S0","V2","V2|noWR"))
    for df in (s0,v2,ab): df["ds"]=df.customer_id.str.split(":").str[0]
    for ds in sorted(s0.ds.unique()):
        a,c,x=(df[df.ds==ds] for df in (s0,v2,ab))
        dec=a[a.role=="decline"].set_index("customer_id"); decv=c[c.role=="decline"].set_index("customer_id").reindex(dec.index); decx=x[x.role=="decline"].set_index("customer_id").reindex(dec.index)
        st=lambda f:f[f.role.isin(["healthy","recovery"])].set_index("customer_id").any_flag
        sa,sc=st(a),st(c).reindex(st(a).index)
        rows.append(dict(bank=b,ds=ds,n_dec=len(dec),s0_det=int(dec.det60.sum()),v2_det=int(decv.det60.sum()),ab_det=int(decx.det60.sum()),n_st=len(sa),s0_w=int(sa.sum()),v2_w=int(sc.sum()),added=int(sc.sum()-sa.sum()),role_counts=a.role.value_counts().to_dict()))
T=pd.DataFrame(rows); T["inc_pts"]=100*T.added/T.n_st; T["gain_pts"]=100*(T.v2_det-T.s0_det)/T.n_dec
pd.set_option("display.width",250); print(T.drop(columns="role_counts").to_string())
print("\nroles per bank (S0 central):"); 
for b in V.BANKS: print(b,vec[b]["S0"]["central"].role.value_counts().to_dict())
print("\nstress increase cells (12): mean %.3f SD %.3f max %.3f"%(T.inc_pts.mean(),T.inc_pts.std(),T.inc_pts.max()))
print("per-bank added/ n_st/ allowance customers:")
for b,g in T.groupby("bank"): n=g.n_st.sum(); print(b,"added",g.added.sum(),"of",n,"allowance",int(0.005*n),"slack",int(0.005*n)-g.added.sum(),"pts/customer %.4f"%(100/n), "cells",g.inc_pts.round(3).tolist())
# pooled contributions
g=T.groupby("bank")[["n_dec","s0_det","v2_det","ab_det"]].sum(); g["gain_cust"]=g.v2_det-g.s0_det; g["share_dec"]=g.n_dec/g.n_dec.sum(); g["share_gain"]=g.gain_cust/g.gain_cust.sum(); g["ab_gain"]=g.ab_det-g.s0_det
g["rate_s0"]=100*g.s0_det/g.n_dec; g["rate_v2"]=100*g.v2_det/g.n_dec
print(g.round(3).to_string()); print("macro-average bank gain %.2f vs pooled %.2f"%(100*((g.v2_det-g.s0_det)/g.n_dec).mean(),100*(g.v2_det.sum()-g.s0_det.sum())/g.n_dec.sum()))
# 3 dependence-aware descriptive intervals (NOT replacing the frozen method)
rng=np.random.default_rng(20261206)
def cellboot(f,B=2000):
    out=[]
    for _ in range(B):
        i=rng.integers(0,len(T),len(T)); t=T.iloc[i]; out.append(f(t))
    return [float(np.percentile(out,2.5)),float(np.percentile(out,97.5))]
print("cluster(cell) bootstrap pooled gain pts",cellboot(lambda t:100*(t.v2_det.sum()-t.s0_det.sum())/t.n_dec.sum()))
for b in V.BANKS:
    gb=T[T.bank==b]
    ci=[]
    for _ in range(4000):
        i=rng.integers(0,len(gb),len(gb)); t=gb.iloc[i]; ci.append(100*t.added.sum()/t.n_st.sum())
    print(b,"seed-cluster bootstrap stress increase pts (3 clusters, very coarse)",np.round(np.percentile(ci,[2.5,97.5]),3),"| max single seed",round(gb.inc_pts.max(),3))
for drop in sorted(T.ds.str[-1].unique()):
    t=T[~T.ds.str.endswith(drop)]; print("leave seed val%s out: pooled gain %.2f; stress pts by bank"%(drop,100*(t.v2_det.sum()-t.s0_det.sum())/t.n_dec.sum()),(100*t.groupby("bank").added.sum()/t.groupby("bank").n_st.sum()).round(3).to_dict())
