#!/usr/bin/env bash
# Copy full-tier scores written on Sherlock back into the local checkout (then commit + push).
set -euo pipefail
REMOTE=${REMOTE:-sherlock}
cd "$(dirname "$0")/../.."
mkdir -p results/scores/full
rsync -az -e "ssh -o BatchMode=yes" "$REMOTE":mgwas-bench/results/scores/full/ results/scores/full/
ls -l results/scores/full/
