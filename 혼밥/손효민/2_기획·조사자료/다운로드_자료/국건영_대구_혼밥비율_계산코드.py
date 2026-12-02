import pandas as pd, numpy as np, os
d = r"C:\Users\Green\.aside\u\0\sessions\2026-11-20_z7HhH772omp7bDc5\tmp\knhanes\x"
df = pd.read_pickle(os.path.join(d, "all.pkl"))
df["stratum"] = df.yr.astype(str) + "_" + df.kstrata.astype("Int64").astype(str)
df["cluster"] = df.yr.astype(str) + "_" + df.psu.astype(str)
meals = {"아침":"L_BR_TO","점심":"L_LN_TO","저녁":"L_DN_TO"}
for k,v in meals.items():
    df[k] = np.where(df[v]==2, 1.0, np.where(df[v]==1, 0.0, np.nan))
valid = df[list(meals)].notna()
df["한끼이상"] = np.where(valid.any(axis=1), (df[list(meals)]==1).any(axis=1).astype(float), np.nan)
df.loc[~valid.any(axis=1), "한끼이상"] = np.nan

def est(sub_all, mask, var, wcol):
    # domain ratio estimate with Taylor linearization over full design of years in sub_all
    y = sub_all[var]
    dmn = mask & y.notna() & sub_all[wcol].notna()
    w = sub_all[wcol].where(dmn, 0.0).fillna(0.0)
    yy = y.fillna(0.0)
    W = w.sum()
    if W == 0: return np.nan, np.nan, 0
    R = (w*yy).sum()/W
    z = w*(yy-R)/W
    t = pd.DataFrame({"h":sub_all.stratum, "c":sub_all.cluster, "z":z})
    zc = t.groupby(["h","c"]).z.sum().reset_index()
    var_ = 0.0
    for h,g in zc.groupby("h"):
        n = len(g)
        if n>1: var_ += n/(n-1)*((g.z-g.z.mean())**2).sum()
    return R*100, np.sqrt(var_)*100, int(dmn.sum())

rows=[]
def run(label, years, region_mask_fn, agefn, extra=None):
    sub = df[df.yr.isin(years)].copy()
    sub["w"] = sub.wt_ntr/len(years)
    m = region_mask_fn(sub) & agefn(sub)
    if extra is not None: m = m & extra(sub)
    r = {"구분":label, "기간": f"{min(years)}" if len(years)==1 else f"{min(years)}-{max(years)}"}
    for var in ["아침","점심","저녁","한끼이상"]:
        p,se,n = est(sub, m, var, "w")
        r[var+"_혼자%"] = round(p,1); r[var+"_95%오차(±)"] = round(1.96*se,1); r[var+"_n"] = n
    rows.append(r)

dg = lambda s: s.region==3
nat = lambda s: s.region.notna()
a19 = lambda s: s.age>=19
a1939 = lambda s: (s.age>=19)&(s.age<=39)
periods = [list(range(2013,2016)), list(range(2016,2019)), list(range(2019,2022)), list(range(2022,2025))]
for y in range(2013,2025): run("대구 19세 이상(연도별)", [y], dg, a19)
for p in periods: run("대구 19세 이상(3년 묶음)", p, dg, a19)
for p in periods: run("전국 19세 이상(3년 묶음, 비교용)", p, nat, a19)
for p in periods: run("대구 19~39세(3년 묶음)", p, dg, a1939)
for p in periods: run("대구 19세 이상 1인가구(3년 묶음)", p, dg, a19, lambda s: s.cfam==1)
for y in [2013,2019,2024]: run("전국 1세 이상(검증용)", [y], nat, lambda s: s.age>=1)
out = pd.DataFrame(rows)
out.to_csv(os.path.join(d,"result.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width",250); pd.set_option("display.max_columns",30)
print(out[["구분","기간"]+[c for c in out.columns if c.endswith("혼자%") or c.endswith("(±)") or c=="점심_n" or c=="한끼이상_n"]].to_string())
