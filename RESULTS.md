# Results

_Generated 2026-11-26 06:53 UTC by `python -m bench report`. Interactive version: the GitHub Pages site built from this repo._

## Tier `quick`

| Method | Version | Recall (BH q<0.05) | FDP (BH) | Recall (BY q<0.01) | FDP (BY) | Null FPR @ 0.05 | Calibration | Avg. precision | Recall @ precision 0.95 | Median time / dataset |
|---|---|---|---|---|---|---|---|---|---|---|
| Fisher's exact | 1.16.3 | 89.0% | 61.6% | 77.0% | 46.2% | 39.8% | Miscalibrated | 0.821 | 43.8% | 1.45 s |
| SimPhyNI | 3.0.0 | 57.6% | 0.5% | 34.4% | 0.0% | 3.3% | Calibrated | 0.937 | 75.6% | 133 s |
| Scoary2 | 0.0.16 | 43.3% | 33.6% | 0.0% | 0.0% | 12.4% | Inflated | 0.61 | 0.0% | 104 s |
| FaST-LMM (pyseer) | 1.4.2 | 24.2% | 29.9% | 16.8% | 17.1% | 7.8% | Inflated | 0.528 | 13.9% | 23.8 s |

## Tier `smoke`

| Method | Version | Recall (BH q<0.05) | FDP (BH) | Recall (BY q<0.01) | FDP (BY) | Null FPR @ 0.05 | Calibration | Avg. precision | Recall @ precision 0.95 | Median time / dataset |
|---|---|---|---|---|---|---|---|---|---|---|
| Fisher's exact | 1.16.3 | 92.0% | 65.4% | 86.0% | 53.8% | 42.4% | Miscalibrated | 0.896 | 68.0% | 7 s |
| SimPhyNI | 3.0.0 | 76.0% | 5.0% | 46.0% | 0.0% | 6.8% | Calibrated | 0.966 | 82.0% | 38.8 s |
| Coinfinder | 1.2.1 | 74.0% | 53.2% | 60.0% | 30.2% | 28.0% | Miscalibrated | 0.907 | 68.4% | 285 s |
| Scoary2 | 0.0.16 | 66.0% | 36.5% | 0.0% | 0.0% | 13.2% | Inflated | 0.827 | 0.0% | 27.1 s |
| Goldfinder (Coinfinder score) | b24da4208c9d1139c00ab517f446a03f48889728 | 48.0% | 86.3% | 0.0% | 0.0% | 76.8% | Miscalibrated | 0.81 | 0.0% | 562 s |
| Goldfinder (subsequent) | b24da4208c9d1139c00ab517f446a03f48889728 | 42.0% | 86.6% | 0.0% | 0.0% | 62.4% | Miscalibrated | 0.706 | 50.0% | 562 s |
| Pagel's test | 2.5-2 | 42.0% | 25.0% | 36.0% | 21.7% | 8.0% | Inflated | 0.76 | 30.0% | 3.93e+03 s |
| Goldfinder (terminal) | b24da4208c9d1139c00ab517f446a03f48889728 | 38.0% | 83.0% | 0.0% | 0.0% | 55.6% | Miscalibrated | 0.698 | 55.2% | 562 s |
| treeWAS Subsequent | f44fe94e394d | 28.0% | 6.7% | 24.0% | 0.0% | 30.0% | Miscalibrated | 0.735 | 46.4% | 412 s |
| treeWAS Terminal | f44fe94e394d | 28.0% | 6.7% | 24.0% | 0.0% | 23.2% | Miscalibrated | 0.77 | 46.4% | 412 s |
| FaST-LMM (pyseer) | 1.4.2 | 26.0% | 35.0% | 22.0% | 15.4% | 8.0% | Inflated | 0.595 | 22.0% | 122 s |
| treeWAS Simultaneous | f44fe94e394d | 26.0% | 23.5% | 22.0% | 21.4% | 16.8% | Miscalibrated | 0.709 | 0.0% | 412 s |
| Goldfinder | b24da4208c9d1139c00ab517f446a03f48889728 | 12.0% | 0.0% | 8.0% | 0.0% | 0.0% | Calibrated | 0.559 | 23.1% | 562 s |

Recall and ranking metrics average over datasets with a planted effect (effect size > 0). FDP is pooled over all datasets, so it includes calls on effect-size-0 datasets, where every call is false. A call counts as true only if the pair is associated and the sign is right. Calibration compares the null FPR at α = 0.05 with α: up to 1.5× is Calibrated, up to 3× is Inflated, and anything above that is Miscalibrated. See [METRICS.md](METRICS.md).
