"""Compare SQL Server (DB) and the learned optimizer (LTR) on imdb-r, query by query.
Usage (from the repo root):
  python tools/compare_results.py DB_RUNTIME_CSV DB_LOG LTR_RUNTIME_CSV LTR_PLANNING_TXT OUT_PREFIX
"""
import os, re, sys
import pandas as pd

TIMEOUT_S = 21600.0  # 6 h, the query timeout used by the scripts

db_csv, db_log, ltr_csv, ltr_plan, out = sys.argv[1:6]

def read_runtime(path):
    df = pd.read_csv(path, index_col=0)
    df = df[["Job", "Time"]].copy()
    df["Job"] = df["Job"].astype(str)
    df["Time"] = pd.to_numeric(df["Time"], errors="coerce")
    return df.drop_duplicates("Job", keep="last").set_index("Job")["Time"]

def db_planning(path):
    plan, job = {}, None
    for line in open(path, errors="ignore"):
        m = re.match(r"enumerate job:\s+\d+\s+(\S+)", line)
        if m:
            job = m.group(1); continue
        m = re.match(r"planning time:\s*([\d.]+)", line)
        if m and job is not None:
            plan[job] = float(m.group(1)); job = None
    return pd.Series(plan, dtype=float)

def ltr_planning(path):
    d = {}
    for line in open(path):
        p = line.split()
        if len(p) == 2:
            d[p[0]] = float(p[1])
    return pd.Series(d, dtype=float)

def structure(job):
    s = open(f"Data/imdb_test/{job}.sql").read()
    frm = re.search(r"FROM(.*?)WHERE", s, re.S | re.I).group(1)
    where = re.split(r"WHERE", s, maxsplit=1, flags=re.I)[1]
    joins = re.findall(r"\b\w+\.\w+\s*=\s*\w+\.\w+\b", where)
    return len(frm.split(",")), len(joins)

db_rt, ltr_rt = read_runtime(db_csv), read_runtime(ltr_csv)
db_pl, ltr_pl = db_planning(db_log), ltr_planning(ltr_plan)
jobs = sorted(set(db_rt.index) | set(ltr_pl.index) | set(ltr_rt.index))

rows = []
for j in jobs:
    tables, joins = structure(j) if os.path.exists(f"Data/imdb_test/{j}.sql") else (None, None)
    r = {"query": j, "tables": tables, "join_preds": joins}
    for name, rt, pl in (("db", db_rt, db_pl), ("ltr", ltr_rt, ltr_pl)):
        t = rt.get(j)
        plan_s = pl.get(j, float("nan")) / 1000
        if t is None or pd.isna(t):
            exec_s, status = float("nan"), "missing"
        elif t == -1:
            exec_s, status = TIMEOUT_S, "timeout"
        elif t < 0:
            exec_s, status = float("nan"), "error"
        else:
            exec_s, status = t / 1000, "ok"
        r[f"{name}_plan_s"] = round(plan_s, 3)
        r[f"{name}_exec_s"] = round(exec_s, 3)
        r[f"{name}_e2e_s"] = round(plan_s + exec_s, 3) if not pd.isna(exec_s) else float("nan")
        r[f"{name}_status"] = status
    rows.append(r)

df = pd.DataFrame(rows).sort_values(["tables", "query"])
both = df.dropna(subset=["db_e2e_s", "ltr_e2e_s"]).copy()
both["exec_winner"] = (both["ltr_exec_s"] < both["db_exec_s"]).map({True: "LTR", False: "DB"})
both["e2e_winner"] = (both["ltr_e2e_s"] < both["db_e2e_s"]).map({True: "LTR", False: "DB"})
both["e2e_speedup_ltr"] = (both["db_e2e_s"] / both["ltr_e2e_s"]).round(2)
df = df.merge(both[["query", "exec_winner", "e2e_winner", "e2e_speedup_ltr"]], on="query", how="left")
df.to_csv(f"{out}.csv", index=False)

pd.set_option("display.width", 200, "display.max_rows", 200)
print(df[["query", "tables", "join_preds", "db_plan_s", "db_exec_s", "db_status",
          "ltr_plan_s", "ltr_exec_s", "ltr_status", "e2e_winner", "e2e_speedup_ltr"]].to_string(index=False))

n = len(both)
print(f"\nQueries with both results: {n} (missing/errors: {', '.join(sorted(set(df['query']) - set(both['query']))) or 'none'})")
print(f"Timeouts (counted as {TIMEOUT_S:.0f} s): DB {sum(df.db_status=='timeout')}, LTR {sum(df.ltr_status=='timeout')}")
print(f"Execution time only : LTR faster on {sum(both.exec_winner=='LTR')}/{n}")
print(f"End-to-end          : LTR faster on {sum(both.e2e_winner=='LTR')}/{n}  -> {', '.join(both[both.e2e_winner=='LTR']['query'])}")

tot = lambda col: both[col].sum() / 60
oracle = both[["db_e2e_s", "ltr_e2e_s"]].min(axis=1).sum() / 60
print("\nTotal workload time (minutes, same queries, end-to-end):")
print(f"  DB only  : {tot('db_e2e_s'):9.1f}")
print(f"  LTR only : {tot('ltr_e2e_s'):9.1f}")
print(f"  Oracle   : {oracle:9.1f}   (best optimizer per query)")

print("\nSimple router 'use LTR if #tables >= k' (in-sample, for intuition only):")
best = None
for k in sorted(both.tables.dropna().unique()) + [99]:
    t = both.apply(lambda x: x.ltr_e2e_s if x.tables >= k else x.db_e2e_s, axis=1).sum() / 60
    print(f"  k={int(k):2d}: {t:9.1f} min")
    best = min(best, (t, k)) if best else (t, k)
print(f"  best k = {int(best[1])} ({best[0]:.1f} min)")

print("\nBy number of tables (median seconds):")
g = both.groupby("tables").agg(n=("query", "count"), db_e2e=("db_e2e_s", "median"),
                                ltr_plan=("ltr_plan_s", "median"), ltr_exec=("ltr_exec_s", "median"),
                                ltr_e2e=("ltr_e2e_s", "median"),
                                ltr_wins=("e2e_winner", lambda s: (s == "LTR").sum()))
print(g.round(1).to_string())

try:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(12, 5)); x = range(len(both))
    ax.bar([i - 0.2 for i in x], both.db_e2e_s, 0.4, label="SQL Server (end-to-end)")
    ax.bar([i + 0.2 for i in x], both.ltr_plan_s, 0.4, label="LTR planning")
    ax.bar([i + 0.2 for i in x], both.ltr_exec_s, 0.4, bottom=both.ltr_plan_s, label="LTR execution")
    ax.set_yscale("log"); ax.set_xticks(list(x)); ax.set_xticklabels(both["query"], rotation=90, fontsize=7)
    ax.set_ylabel("seconds (log)"); ax.legend(); ax.set_title("imdb-r: SQL Server vs LTR (queries sorted by #tables)")
    fig.tight_layout(); fig.savefig(f"{out}.png", dpi=150); print(f"\nsaved {out}.png")
except ImportError:
    print("\n(matplotlib not available: no figure, the CSV is enough)")
print(f"saved {out}.csv")
