#!/usr/bin/env bash
# Submit the full tier (or another tier) as one SLURM array per method, sized from each
# method's hpc: block, plus a collect job that runs when they all finish.
#   ./submit.sh                     # all methods, full tier, only unfinished tasks
#   TIER=full ./submit.sh coinfinder treewas
#   PILOT=1 ./submit.sh             # one task per method, no collect job: measure before scaling
set -euo pipefail
source "$(dirname "$0")/config.sh"
cd "$BENCH_ROOT"
TIER=${TIER:-full}
methods=${*:-all}
for m in $("$BENCH_PY" -m bench list | awk '{print $1}'); do
  [ "$methods" != all ] && [[ " $methods " != *" $m "* ]] && continue
  v=$("$BENCH_PY" -m bench list | awk -v m="$m" '$1==m{print $2}')
  [ -f "$BENCH_ENVS/$m-$v/.bench_env_spec" ] || { echo "missing env for $m $v: run build_envs.sbatch first"; exit 1; }
done
mkdir -p "$LOGS" "$SCRATCH/mgwas-bench/tasks"
ids=()
"$BENCH_PY" -m bench tasks $methods --tier "$TIER" --todo | tail -n +2 > "$SCRATCH/mgwas-bench/tasks/all.tsv"
for m in $(cut -f1 "$SCRATCH/mgwas-bench/tasks/all.tsv" | sort -u); do
  base="$SCRATCH/mgwas-bench/tasks/${TIER}_${m}"
  rm -f "$base".part*.tsv "$base".tsv
  # one array per <= MAX_ARRAY tasks (SLURM MaxArraySize)
  awk -F'\t' -v m="$m" -v max="$MAX_ARRAY" -v base="$base" -v pilot="${PILOT:-}" \
    '$1==m && !(pilot && n >= 1) {f = sprintf("%s.part%02d.tsv", base, int(n++ / max)); print > f}' \
    "$SCRATCH/mgwas-bench/tasks/all.tsv"
  for t in "$base".part*.tsv; do
    n=$(wc -l < "$t")
    read -r _ _ _ cpus mem hours < "$t"
    id=$(sbatch --parsable --job-name="mgwas-$m" --partition="$PARTITION" \
          --array="0-$((n - 1))%$MAX_PARALLEL" --cpus-per-task="$cpus" --mem="${mem}G" \
          --time="$hours:00:00" --output="$LOGS/$m-%A_%a.out" \
          --export=ALL,TASKS="$t",TIER="$TIER" "$BENCH_ROOT/hpc/sherlock/task.sbatch")
    echo "$m: $n tasks, ${cpus} cpus, ${mem} GB, ${hours} h each -> job $id"
    ids+=("$id")
  done
done
[ ${#ids[@]} -eq 0 ] && { echo "nothing to run"; exit 0; }
[ -n "${PILOT:-}" ] && { echo "pilot submitted (no collect job); check seff/sacct, then run ./submit.sh"; exit 0; }
dep=$(IFS=:; echo "${ids[*]}")
cid=$(sbatch --parsable --partition="$PARTITION" --dependency="afterany:$dep" \
      --output="$LOGS/collect-%j.out" --export=ALL,TIER="$TIER" "$BENCH_ROOT/hpc/sherlock/collect.sbatch")
echo "collect: job $cid (after ${ids[*]})"
