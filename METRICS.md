# Metrics

Every method returns a raw p-value and a sign (+1 co-occurrence, −1 avoidance) for each labelled
pair. The benchmark applies multiple-testing correction itself, so every method is judged by the
same rule. Code: [`bench/metrics.py`](bench/metrics.py).

## Ground truth

- Each dataset (one tree × one effect size) has 300 positive, 300 negative and 3,000 independent
  pairs, as in the paper. Tiers use nested subsets of them (see [`config/tiers.yaml`](config/tiers.yaml)).
- At **effect size 0** the "interacting" pairs are simulated with no interaction, so every pair in
  those datasets is scored as null.
- A **hit** is a truly associated pair *reported with the right sign*. A significant call with the
  wrong sign counts as a false discovery.
- A pair the method did not return (filtered, failed, timed out) is scored as p = 1 with no sign.
  `coverage` reports the share of pairs that were returned.

## Per dataset

| Metric | Definition |
|---|---|
| `recall_BH@0.05` | **Headline.** Share of true pairs called at Benjamini–Hochberg q < 0.05 with the right sign |
| `fdp_BH@0.05` | Observed false-discovery proportion among BH calls (null pairs called + sign errors) / calls |
| `recall_BY@0.01`, `fdp_BY@0.01` | Same with Benjamini–Yekutieli at q < 0.01, the paper's significance rule |
| `recall_BY@0.05`, `fdp_BY@0.05` | BY at q < 0.05, a strict option at the headline level |
| `recall_<sel>[<stratum>]` | Recall within D-statistic strata (low / mid / high independence; low = clade-driven) |
| `null_fpr@α`, `null_fpr_ratio@α` | Share of independent pairs with raw p < α (α = 0.05, 0.01), and that share ÷ α |
| `null_ks` | Kolmogorov–Smirnov distance between null p-values and Uniform(0, 1) |
| `null_lambda_gc` | Genomic-control λ: median χ²₁ of null p-values ÷ 0.4549 |
| `avg_precision` | Average precision (area under the PR curve) of hits ranked by −log10 p |
| `recall@prec0.95` | Largest recall at which precision is ≥ 0.95 along that ranking: how far down the list the results can be trusted |
| `pr_auc_pos/neg`, `roc_auc_pos/neg` | The paper's per-direction curves: score = −log10 p, negated when the sign is wrong |
| `sign_error_rate` | Among true pairs with p < 0.05, the share reported with the wrong sign |
| `confounder_fpr@0.05`, `confounder_bh@0.05` | Share of confounder pairs (co-gained, physically linked; `panx-cogain`) with p < 0.05 / called at BH q < 0.05, overall and by A's Fitch events (`[<=5]`, `[6-20]`, `[>20]`). Lower is better. Confounders are excluded from `null_fpr`. |
| `null_fpr@0.05[<class>]` | Null FPR per null class (e.g. the `panx-hardnull` classes) |
| `wall_s`, `max_rss_mb` | Wall time and peak memory of the wrapper, including tree/ACR preprocessing |

## Aggregation (leaderboard)

The leaderboard shows four metrics, in this order, and ranks methods by the first:

1. **Average precision** (`avg_precision`): ranking quality, independent of any threshold.
2. **FPR** (`null_fpr@0.05`): share of independent pairs with p < 0.05.
3. **Recall** (`recall_BH@0.05`): share of planted pairs called at BH q < 0.05. It pools every planted
   strength, including the weakest, which no calibrated method can detect, so it is below 1 even for an
   ideal method. The leaderboard also shows **recall at each strength** (`recall_at[<strength>]`):
   per effect size in the paper tiers, per |I| in the PanX tiers (mean of I = +v and I = −v, which have
   equal numbers of pairs).
4. **Calibration**: FPR relative to α (labels below).

Every other metric in the table above is still computed and published in the per-dataset score files.

Two tiers rank differently, because average precision is undefined or beside the point there:
`panx-cogain` ranks by `confounder_bh@0.05` (lower is better: co-location is a confounder) and
`panx-hardnull` (all pairs null) ranks by `null_fpr@0.05`. See [docs/DATASETS.md](docs/DATASETS.md).

- Recall and ranking metrics are averaged over datasets with effect size > 0.
- FDP is **pooled** across all datasets: Σ false calls / Σ calls. This includes effect-size-0 datasets,
  where every call is false.
- The null FPR is pooled over every dataset's independent pairs.
- **Calibration** is labelled from null FPR at α = 0.05: up to 1.5× α is *Calibrated*, up to 3× is
  *Inflated*, and more than 3× is *Miscalibrated*.
- Each method's leaderboard row uses its newest benchmarked version. Older versions stay in
  `results/scores/` and appear in the history panels.

## Tiers

| Tier | Data | Purpose |
|---|---|---|
| `smoke` | 1 tree, effect sizes {0, 2}, 25 + 25 + 100 pairs | CI wiring check, run on every PR; too small to rank methods |
| `quick` | 4 trees, effect sizes {0, 0.5, 1, 2}, 100 + 100 + 600 pairs | Refreshed automatically for every new release |
| `full` | 11 trees × 6 effect sizes × 3,600 pairs | The paper's design; dispatched manually (slow methods need a self-hosted runner) |
