#!/usr/bin/env bash
# Progress: queued/running jobs and finished results per method.
source "$(dirname "$0")/config.sh"
cd "$BENCH_ROOT"
squeue -u "$USER" -n "$(squeue -u "$USER" -h -o %j | grep '^mgwas-' | sort -u | paste -sd,)" -o "%.18i %.14j %.8T %.10M %R" 2>/dev/null | head -30
TIER=${TIER:-full}
for d in results/raw/"$TIER"/*/*/; do
  ok=$(grep -l '"status": "ok"' "$d"*.json 2>/dev/null | wc -l)
  bad=$(grep -L '"status": "ok"' "$d"*.json 2>/dev/null | wc -l)
  echo "$(basename "$(dirname "$d")") $(basename "$d"): $ok ok, $bad failed"
done
"$BENCH_PY" -m bench tasks all --tier "$TIER" --todo | tail -n +2 | cut -f1 | sort | uniq -c | sed 's/^/  remaining: /'
