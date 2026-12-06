#!/bin/bash
# Step 2 for the training variants, one after the other (run on the VM, from the repo root):
#   nohup bash tools/gen_variant_data.sh > logs/gen_variant_data.log 2>&1 &
# Uses only the subplans and estimated costs already in Data/subplans_imdb39reshuff/ (no query is executed).
for combo in "linearR Q6D10PrevLogTree53435600%1" "logratio Q6D10PrevTree53435600%1" "logratio Q6D10PrevLogTree53435600%1"; do
  read SF PF <<< "$combo"
  echo "=== $(date '+%F %T') start $SF $PF"
  python3 -u generate_train_data_VM.py --workload imdb39reshuff --postfix "$PF" --nr_jobs 1000 --score_func "$SF" \
    > "logs/gen_${SF}_${PF}.log" 2>&1 || { echo "FAILED $SF $PF, see logs/gen_${SF}_${PF}.log"; exit 1; }
  echo "=== $(date '+%F %T') done  $SF $PF"
done
ls -la Data/training_data/
