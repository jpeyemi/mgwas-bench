#!/usr/bin/env bash
#SBATCH --job-name=mgwas-envs
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=%x-%j.out
# Build every method's environment, then run the smoke tier for all methods as a
# check that each wrapper works on Linux before the full tier is submitted.
set -euo pipefail
source "${BENCH_ROOT:-$GROUP_HOME/mgwas-bench}/hpc/sherlock/config.sh"
cd "$BENCH_ROOT"
export TMPDIR="${L_SCRATCH:-${SCRATCH}/tmp}"; mkdir -p "$TMPDIR"
for m in $("$BENCH_PY" -m bench list | awk '{print $1}'); do
  echo "=== env $m"; "$BENCH_PY" -m bench env "$m" || echo "ENV FAILED: $m"
done
echo "=== smoke tier"
"$BENCH_PY" -m bench run all --tier smoke --threads "$SLURM_CPUS_PER_TASK" || true
"$BENCH_PY" -m bench report --tiers smoke >/dev/null
grep -A20 'Tier `smoke`' RESULTS.md || true
