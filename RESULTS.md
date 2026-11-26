# Results

_Generated 2026-11-26 04:07 UTC by `python -m bench report`. Interactive version: the GitHub Pages site built from this repo._

## Tier `smoke`

| Method | Version | Recall (BH q<0.05) | FDP (BH) | Recall (BY q<0.01) | FDP (BY) | Null FPR @ 0.05 | Calibration | Avg. precision | Recall @ precision 0.95 | Median time / dataset |
|---|---|---|---|---|---|---|---|---|---|---|
| Fisher's exact | 1.16.3 | 92.0% | 65.4% | 86.0% | 53.8% | 42.4% | Miscalibrated | 0.896 | 68.0% | 1.67 s |
| SimPhyNI | 2.0.0 | 90.0% | 23.7% | 68.0% | 2.9% | 19.6% | Miscalibrated | 0.967 | 84.0% | 105 s |

Recall and ranking metrics average over datasets with a planted effect (effect size > 0). FDP is pooled over all datasets, so it includes calls on effect-size-0 datasets, where every call is false. A call counts as true only if the pair is associated and the sign is right. Calibration compares the null FPR at α = 0.05 with α: up to 1.5× is Calibrated, up to 3× is Inflated, and anything above that is Miscalibrated. See [METRICS.md](METRICS.md).
