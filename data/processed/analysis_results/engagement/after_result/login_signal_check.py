import sys,numpy as np,pandas as pd
from sklearn.metrics import roc_auc_score as auc
from eval import eng_run as X
b=sys.argv[1]; D=X.load_bank(b); sc=pd.read_parquet(X.OUT/f"scores_{b}.parquet").rename(columns={"A":"runA"})
out=[]
for w in ("central","strong","few_strong"):
    P=[]
    for i in X.SEEDS:
        d=X.with_sessions(D[i],b,i,w)
        e=pd.read_parquet(X.feature_path(b,i,w).with_suffix(".simulator.parquet"))[["customer_id","disengages","disengage_day"]].rename(columns={"customer_id":"raw_id"})
        d=d.merge(e,on="raw_id",how="left").merge(sc[["customer_id","month","runA",f"B|{w}"]],on=["customer_id","month"])
        d["day"]=(d.month+pd.offsets.MonthBegin(1)-pd.Timestamp("2023-02-01")).dt.days-d.disengage_day
        P.append(d)
    d=pd.concat(P); fall=d[d.disengages&d.day.between(30,120)]; oth=d[~d.disengages]
    print(b,w,"login ratio median: 30-120 days after a real fall",round(fall.ses_logins_ratio.median(),2),"| others",round(oth.ses_logins_ratio.median(),2),"| others below 0.6:",round(100*(oth.ses_logins_ratio<.6).mean(),2),"% | fallers below 0.6:",round(100*(fall.ses_logins_ratio<.6).mean(),1),"%")
    y=d[d.y_e2.notna()]; k=y.disengages|(y.y_e2==0)
    for n,q in (("all",y),("disengagers' positives vs all negatives",y[k])):
        print("   AUC",n,"A",round(auc(q.y_e2,q.runA),3),"B",round(auc(q.y_e2,q[f"B|{w}"]),3),"positives",int(q.y_e2.sum()))
tr=pd.concat([X.with_sessions(D[k],b,k,"strong") for k in (2,3)],ignore_index=True); cols=X.arm_columns(b,"B")
m=X.fit(tr,cols,7); g=pd.Series(m.booster_.feature_importance("gain"),cols); g=100*g/g.sum()
print(b,"strong: trees",m.best_iteration_,"session share of gain %",round(g[list(X.F.SESSION)].sum(),1),g.sort_values(ascending=False).head(8).round(1).to_dict())
