"""Would SQL Server's own *estimate* recognise the long queries?

For every imdb-r query it reads SQL Server's chosen plan (results/enumerated_plans_DB/...),
takes the estimated cost of the whole query (StatementSubTreeCost) and compares it with
the real execution time of SQL Server's plan and of the LTR plan.

Usage (VM, repo root, any Python with pandas):
  python3 est_cost_routing.py \
     results/enumerated_plans_DB/imdb_test/iterNone \
     experiments/dataset_imdb_workload_imdb-r_enum_DB_iter_None_runtime.csv \
     "experiments/dataset_imdb_workload_imdb-r_enum_Ada_rank_MODEL_*full201_iter_None_runtime.csv"
Times: execution only (planning excluded); a timeout (-1) counts as 21600 s.
"""
import glob, os, sys
import xml.etree.ElementTree as ET
import pandas as pd

NS = "{http://schemas.microsoft.com/sqlserver/2004/07/showplan}"
TIMEOUT = 21600.0


def plan_xml(path):
    text = open(path).read()
    start = text.find("USE PLAN N'")
    if start == -1:
        return None
    start += len("USE PLAN N'")
    return text[start:text.rfind("')")].replace("''", "'")


def load_runtimes(path):
    df = pd.read_csv(path, index_col=0)
    return {str(j): (TIMEOUT if t < 0 else t / 1000) for j, t in zip(df["Job"], df["Time"])}


plans_dir, db_csv, ltr_pattern = sys.argv[1], sys.argv[2], sys.argv[3]
ltr_csv = sorted(glob.glob(ltr_pattern))[0]
db, ltr = load_runtimes(db_csv), load_runtimes(ltr_csv)

rows = []
for job in sorted(os.listdir(plans_dir)):
    f = os.path.join(plans_dir, job, "0.txt")
    xml = plan_xml(f) if os.path.exists(f) else None
    if xml is None or job not in db or job not in ltr:
        continue
    stmt = ET.fromstring(xml).find(f".//{NS}StmtSimple")
    rows.append({"query": job,
                 "est_cost": float(stmt.get("StatementSubTreeCost")),
                 "est_rows": float(stmt.get("StatementEstRows", 0)),
                 "sql_s": db[job], "ltr_s": ltr[job]})

d = pd.DataFrame(rows).sort_values("est_cost", ascending=False).reset_index(drop=True)
d["est_rank"] = d.index + 1
d["long_real"] = d.sql_s > 30
d["ltr_faster"] = d.ltr_s < d.sql_s
pd.set_option("display.width", 200)
print(f"{len(d)} queries (LTR results from {os.path.basename(ltr_csv)})\n")
print("Spearman correlation estimated cost vs real SQL Server time:",
      round(d.est_cost.corr(d.sql_s, method="spearman"), 2))

print("\nThe really long queries (SQL Server > 30 s): where does the estimate put them? (rank 1 = most expensive estimate)")
print(d[d.long_real][["query", "est_cost", "est_rank", "sql_s", "ltr_s"]].round(1).to_string(index=False))

print("\nTop 15 by estimated cost:")
print(d.head(15)[["query", "est_cost", "sql_s", "ltr_s", "ltr_faster"]].round(1).to_string(index=False))

print("\nIf 'long' = estimated cost above a threshold (top-N estimated queries):")
print(f"{'top N':>6} {'cost >=':>10} {'real long caught':>17} {'LTR faster':>11} {'SQL total min':>14} {'LTR total min':>14} {'router total min':>17}")
always_sql = d.sql_s.sum() / 60
for n in [3, 5, 6, 8, 10, 15, 20]:
    sel = d.head(n)
    router = (sel.ltr_s.sum() + d.iloc[n:].sql_s.sum()) / 60
    print(f"{n:>6} {sel.est_cost.min():>10.1f} {int(sel.long_real.sum()):>11}/{int(d.long_real.sum())} "
          f"{int(sel.ltr_faster.sum()):>8}/{len(sel)} {sel.sql_s.sum()/60:>14.1f} {sel.ltr_s.sum()/60:>14.1f} {router:>17.1f}")
print(f"\nAlways SQL Server: {always_sql:.1f} min · always LTR: {d.ltr_s.sum()/60:.1f} min")
d.to_csv("results/est_cost_routing.csv", index=False)
print("saved results/est_cost_routing.csv")
