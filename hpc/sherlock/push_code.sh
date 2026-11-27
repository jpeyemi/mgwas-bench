#!/usr/bin/env bash
# Copy the local checkout to Sherlock ($REMOTE:mgwas-bench). Never touches files the cluster
# writes (full-tier scores, raw results, envs), so it is safe while jobs are running.
set -euo pipefail
REMOTE=${REMOTE:-sherlock}
cd "$(dirname "$0")/../.."
rsync -az --delete -e "ssh -o BatchMode=yes" \
  --exclude .envs --exclude results/raw --exclude results/scores/full --exclude site/_build \
  --exclude __pycache__ --exclude .DS_Store --exclude RESULTS.md \
  ./ "$REMOTE":mgwas-bench/
