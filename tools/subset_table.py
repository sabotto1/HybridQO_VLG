"""Per-query execution time of SQL Server's plan vs each model's plan (chosen plan only, planning excluded).
Usage (repo root, on the VM):
  python3 tools/subset_table.py experiments/dataset_imdb_workload_imdb-r_enum_DB_iter_None_runtime.csv \
          "results/dataset_imdb_workload_imdb-r_enum_Ada_rank_MODEL_*_iter_long_runtime.csv" \
          "experiments/dataset_imdb_workload_imdb-r_enum_Ada_rank_MODEL_*full201_iter_None_runtime.csv"
Times in seconds. A timeout (-1 in the csv) is shown as 'timeout' and counted as a loss against SQL Server.
"Long" = SQL Server takes more than --long seconds (default 30).
"""
import argparse, glob
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("db_csv")
ap.add_argument("model_csvs", nargs="+")
ap.add_argument("--long", type=float, default=30.0)
a = ap.parse_args()

def load(path):
    df = pd.read_csv(path, index_col=0)
    return {str(j): float(t) / 1000 for j, t in zip(df["Job"], df["Time"])}

db = load(a.db_csv)
cols = {}
for pattern in a.model_csvs:
    for path in sorted(glob.glob(pattern)):
        name = path.split("ITER_")[-1].replace("_runtime.csv", "")
        cols[name] = load(path)
if not cols:
    raise SystemExit("no model runtime csv found")

jobs = sorted(set().union(*[set(c) for c in cols.values()]), key=lambda j: -db.get(j, 0))
rows = []
for job in jobs:
    row = {"query": job, "SQL Server (s)": round(db[job], 1) if job in db else None}
    for name, c in cols.items():
        t = c.get(job)
        row[name] = None if t is None else ("timeout" if t < 0 else round(t, 1))
    rows.append(row)
pd.set_option("display.width", 250)
print(pd.DataFrame(rows).set_index("query").to_string())

for label, group in [(f"LONG (SQL Server > {a.long:g} s)", [j for j in jobs if db.get(j, 0) > a.long]),
                     (f"SHORT (SQL Server <= {a.long:g} s)", [j for j in jobs if 0 <= db.get(j, 0) <= a.long])]:
    if not group:
        continue
    print(f"\n{label}: {len(group)} queries, SQL Server total {round(sum(db[j] for j in group), 1)} s")
    for name, c in cols.items():
        done = [j for j in group if j in c]
        wins = sum(1 for j in done if 0 <= c[j] < db[j])
        tos = sum(1 for j in done if c[j] < 0)
        tot = sum(c[j] for j in done if c[j] >= 0)
        print(f"  {name}: faster on {wins}/{len(done)}, timeouts {tos}, total of finished queries {round(tot, 1)} s")
