#!/usr/bin/env bash
# One array element = one line of a task table written by submit.sh:
#   method  dataset  shard(K/N or -)  cpus  mem_gb  hours
set -euo pipefail
source "${BENCH_ROOT:-$GROUP_HOME/mgwas-bench}/hpc/sherlock/config.sh"
cd "$BENCH_ROOT"
line=$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "$TASKS")
read -r method dataset shard cpus mem hours <<<"$line"
export TMPDIR="${L_SCRATCH:-${SCRATCH}/tmp}"; mkdir -p "$TMPDIR"
export BENCH_TIMEOUT_MIN=$(( hours * 60 - 10 ))
args=(--tier "$TIER" --datasets "$dataset" --threads "$SLURM_CPUS_PER_TASK" --no-score)
[ "$shard" != "-" ] && args+=(--shard "$shard")
echo "$(date "+%F %T") $method $dataset shard=$shard on $(hostname)"
"$BENCH_PY" -m bench run "$method" "${args[@]}"
