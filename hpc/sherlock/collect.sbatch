#!/usr/bin/env bash
#SBATCH --job-name=mgwas-collect
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=%x-%j.out
# Runs after the arrays: merge shards, score, rebuild the report, commit and push scores.
set -euo pipefail
source "${BENCH_ROOT:-$GROUP_HOME/mgwas-bench}/hpc/sherlock/config.sh"
cd "$BENCH_ROOT"
"$BENCH_PY" -m bench merge all --tier "${TIER:-full}"
"$BENCH_PY" -m bench report
git add results/scores RESULTS.md
if git diff --cached --quiet; then echo "no new scores"; exit 0; fi
git commit -m "${TIER:-full}-tier results from Sherlock ($(date +%F))"
git pull --rebase && git push || echo "push failed: push from $BENCH_ROOT by hand (git push)"
