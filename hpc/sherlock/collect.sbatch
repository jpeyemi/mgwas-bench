#!/usr/bin/env bash
#SBATCH --job-name=mgwas-collect
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=%x-%j.out
# Runs after the arrays: merge shards, score, rebuild the report. Scores land in
# $BENCH_ROOT/results/scores/; copy them back and push from a machine with GitHub access.
set -euo pipefail
source "${BENCH_ROOT:-$HOME/mgwas-bench}/hpc/sherlock/config.sh"
cd "$BENCH_ROOT"
"$BENCH_PY" -m bench merge all --tier "${TIER:-full}"
"$BENCH_PY" -m bench report
ls -l results/scores/"${TIER:-full}"/
