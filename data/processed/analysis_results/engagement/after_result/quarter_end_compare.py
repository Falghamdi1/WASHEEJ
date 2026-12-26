import sys,pathlib,pandas as pd
from eval import eng_run as X
S=pathlib.Path(sys.argv[1])/"noqend"; d={b:pd.read_parquet(S/f"scores_{b}.parquet") for b in X.BANKS}; c={b:X.V.Ctx(b) for b in X.BANKS}
T=lambda col,be,src=None:{b:X.transfer(d[b],c[b],col,be,src) for b in X.BANKS}; det=lambda t:[t[b][i]["det"] for b in X.BANKS for i in X.SEEDS]
be=X.common_allowance(*({x:X.cells(T(col,x))["bound"]<=X.CAP+1e-9 for x in X.BETAS} for col in ("A","B|central"))); print("allowance",be); a=T("A",be)
for col,src in (("B|central",None),("B|null",None),("B|poor_feed","B|central"),("B|more_harmless","B|central")):
    t=T(col,be,src); g=X.paired(det(t),det(a)); r=X.cells(t); print(col,round(g["gain_pts"],2),[round(z,2) for z in g["ci95_pts"]],g["detected"],"/",g["reference"],"worst",round(r["worst"],2),{k:round(v,2) for k,v in r["by_bank"].items()})
