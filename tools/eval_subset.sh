#!/bin/bash
# Quick evaluation of trained models on a fixed subset of imdb-r (run on the VM, from the repo root, one model after the other):
#   nohup bash tools/eval_subset.sh MODEL_NAME_1 MODEL_NAME_2 ... > logs/eval_subset.log 2>&1 &
# Each model: LTR plan enumeration + execution of the chosen plans, only for the queries in ONLY_JOBS,
# with a 10-minute query timeout (QUERY_TIMEOUT_S). -1 in the runtime csv = timeout.
# Long queries (slow for SQL Server) with a timeout just above SQL Server's time, in a separate result file:
#   ONLY_JOBS=31b,21c,15a,8b,19b QUERY_TIMEOUT_S=6300 EVAL_ITER=long nohup bash tools/eval_subset.sh MODEL ... &
export ONLY_JOBS=${ONLY_JOBS:-31b,21c,15a,8b,19b,22a,22b,25a,11c,5a,16a}
export QUERY_TIMEOUT_S=${QUERY_TIMEOUT_S:-600}
for MODEL in "$@"; do
  echo "=== $(date '+%F %T') start $MODEL"
  python3 -u LTR_enumerate_plans_VM.py --emd Ada --tq imdb-r --db imdb --mn "$MODEL" --iter "${EVAL_ITER:-subset}" \
    > "logs/eval_subset_${MODEL##*ITER_}.log" 2>&1
  echo "=== $(date '+%F %T') done  $MODEL (exit $?)"
done
