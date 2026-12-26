import sys,pathlib,numpy as np,pandas as pd
from eval import eng_run as X
from simgen import engagement as G
REAL=X.OUT; S=pathlib.Path(sys.argv[2]); b=sys.argv[1]
G._season=lambda cal,s: 1+0.5*((0.22 if s in G.RETAIL else -0.10)*cal.ramadan-0.08*cal.hajj-(0.12 if s in G.BUILDERS else 0.04)*cal.summer)
X.OUT=S/"noqend"; W=("central","null","poor_feed","more_harmless")
for i in X.SEEDS:
    for w in W:
        r=G.from_dataset(X.P7.src(b,"central",i),w); months=pd.date_range(r.days[0],r.days[-1],freq="MS")[X.MIN_HISTORY:]
        x=X.F.columns(r,months+pd.offsets.MonthBegin(1)).assign(month=lambda d:d.A-pd.offsets.MonthBegin(1)).drop(columns="A")
        p=X.feature_path(b,i,w); p.parent.mkdir(parents=True,exist_ok=True); x.to_parquet(p,index=False); del r
D=X.load_bank(b); cols=X.arm_columns(b,"B"); df=pd.read_parquet(REAL/f"scores_{b}.parquet")[["customer_id","month","seed","A"]]; parts=[]
for i in X.SEEDS:
    q=D[i][["customer_id","month"]].copy()
    for w in ("central","null"):
        m=X.fit(pd.concat([X.with_sessions(D[k],b,k,w) for k in X.SEEDS if k!=i],ignore_index=True),cols,X.leaves(b)); q[f"B|{w}"]=X.M.lgbm_score(m,X.with_sessions(D[i],b,i,w),cols)
        if w=="central":
            for s in X.STRESSED: q[f"B|{s}"]=X.M.lgbm_score(m,X.with_sessions(D[i],b,i,s),cols)
    parts.append(q)
df.merge(pd.concat(parts),on=["customer_id","month"],validate="1:1").to_parquet(X.OUT/f"scores_{b}.parquet",index=False); print("ok",b)
