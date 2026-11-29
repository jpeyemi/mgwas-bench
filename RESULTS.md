# Results

_Generated 2026-11-29 13:57 UTC by `python -m bench report`. Interactive version: the GitHub Pages site built from this repo._

## Tier `full`

| Rank | Method | Version | Average precision | FPR (null pairs, p < 0.05) | Recall (BH q < 0.05) | Calibration |
|---|---|---|---|---|---|---|
| 1 | SimPhyNI | 3.0.0rc1 | 0.823 | 2.7% | 43.9% | Calibrated |
| 2 | Coinfinder | 1.2.1 | 0.72 | 24.3% | 57.6% | Miscalibrated |
| 3 | Fisher's exact | 1.16.3 | 0.673 | 39.3% | 80.4% | Miscalibrated |
| 4 | treeWAS Simultaneous | f44fe94e394d | 0.564 | 20.2% | 25.9% | Miscalibrated |
| 5 | treeWAS Subsequent | f44fe94e394d | 0.551 | 37.1% | 24.2% | Miscalibrated |
| 6 | treeWAS Terminal | f44fe94e394d | 0.551 | 33.6% | 23.5% | Miscalibrated |
| 7 | Scoary2 | 0.0.16 | 0.412 | 12.0% | 31.7% | Inflated |
| 8 | FaST-LMM (pyseer) | 1.4.2 | 0.362 | 7.9% | 17.3% | Inflated |

## Tier `panx-plasmode`

| Rank | Method | Version | Average precision | FPR (null pairs, p < 0.05) | Recall (BH q < 0.05) | Calibration |
|---|---|---|---|---|---|---|
| 1 | SimPhyNI | 3.0.0rc1 | 0.563 | 2.0% | 2.9% | Calibrated |
| 2 | treeWAS Simultaneous | f44fe94e394d | 0.426 | 17.3% | 7.8% | Miscalibrated |
| 3 | Fisher's exact | 1.16.3 | 0.408 | 36.2% | 36.0% | Miscalibrated |
| 4 | FaST-LMM (pyseer) | 1.4.2 | 0.399 | 7.7% | 7.3% | Inflated |
| 5 | Scoary2 | 0.0.16 | 0.359 | 16.4% | 13.7% | Miscalibrated |
| 6 | treeWAS Terminal | f44fe94e394d | 0.349 | 4.0% | 1.4% | Calibrated |
| 7 | treeWAS Subsequent | f44fe94e394d | 0.307 | 4.5% | 0.7% | Calibrated |

## Tier `panx-cogain`

Ranked by the share of co-gained (physically linked) pairs flagged at BH q < 0.05. Lower is better: co-location is a confounder, not evidence of epistasis.

| Rank | Method | Version | Co-gained pairs flagged (BH q < 0.05) | Flagged, A with ≤ 5 events | Flagged at p < 0.05 | FPR (independent pairs) | Calibration |
|---|---|---|---|---|---|---|---|
| 1 | treeWAS Subsequent | f44fe94e394d | 1.4% | 3.7% | 10.7% | 4.2% | Calibrated |
| 2 | SimPhyNI | 3.0.0rc1 | 1.7% | 0.9% | 15.7% | 2.0% | Calibrated |
| 3 | treeWAS Terminal | f44fe94e394d | 3.0% | 4.0% | 13.3% | 3.3% | Calibrated |
| 4 | Scoary2 | 0.0.16 | 28.6% | 35.2% | 43.0% | 15.0% | Miscalibrated |
| 5 | treeWAS Simultaneous | f44fe94e394d | 34.1% | 22.5% | 48.6% | 17.7% | Miscalibrated |
| 6 | FaST-LMM (pyseer) | 1.4.2 | 42.8% | 22.0% | 50.5% | 8.4% | Inflated |
| 7 | Fisher's exact | 1.16.3 | 49.6% | 50.4% | 57.7% | 34.3% | Miscalibrated |

## Tier `panx-hardnull`

| Rank | Method | Version | Average precision | FPR (null pairs, p < 0.05) | Recall (BH q < 0.05) | Calibration |
|---|---|---|---|---|---|---|
| 1 | SimPhyNI | 3.0.0rc1 | – | 2.7% | – | Calibrated |
| 2 | treeWAS Terminal | f44fe94e394d | – | 4.8% | – | Calibrated |
| 3 | treeWAS Subsequent | f44fe94e394d | – | 4.9% | – | Calibrated |
| 4 | FaST-LMM (pyseer) | 1.4.2 | – | 9.6% | – | Inflated |
| 5 | Scoary2 | 0.0.16 | – | 13.0% | – | Inflated |
| 6 | treeWAS Simultaneous | f44fe94e394d | – | 15.0% | – | Miscalibrated |
| 7 | Fisher's exact | 1.16.3 | – | 36.9% | – | Miscalibrated |

FPR by null class (p < 0.05):

| Method | clade shift | burst | restricted |
|---|---|---|---|
| SimPhyNI | 2.2% | 1.7% | 4.2% |
| treeWAS Terminal | 3.0% | 2.3% | 9.2% |
| treeWAS Subsequent | 3.0% | 3.0% | 8.6% |
| FaST-LMM (pyseer) | 10.2% | 9.1% | 9.5% |
| Scoary2 | 16.1% | 16.9% | 5.8% |
| treeWAS Simultaneous | 20.8% | 20.1% | 4.2% |
| Fisher's exact | 33.8% | 32.8% | 44.2% |

## Tier `panx-joint`

| Rank | Method | Version | Average precision | FPR (null pairs, p < 0.05) | Recall (BH q < 0.05) | Calibration |
|---|---|---|---|---|---|---|
| 1 | SimPhyNI | 3.0.0rc1 | 0.764 | 2.1% | 18.6% | Calibrated |
| 2 | Fisher's exact | 1.16.3 | 0.631 | 36.6% | 62.1% | Miscalibrated |
| 3 | treeWAS Simultaneous | f44fe94e394d | 0.612 | 15.8% | 17.1% | Miscalibrated |
| 4 | Scoary2 | 0.0.16 | 0.587 | 11.0% | 26.0% | Inflated |
| 5 | FaST-LMM (pyseer) | 1.4.2 | 0.524 | 9.9% | 18.8% | Inflated |
| 6 | treeWAS Terminal | f44fe94e394d | 0.505 | 6.5% | 10.9% | Calibrated |
| 7 | treeWAS Subsequent | f44fe94e394d | 0.463 | 6.3% | 8.7% | Calibrated |

## Tier `quick`

| Rank | Method | Version | Average precision | FPR (null pairs, p < 0.05) | Recall (BH q < 0.05) | Calibration |
|---|---|---|---|---|---|---|
| 1 | SimPhyNI | 3.0.0rc1 | 0.937 | 3.3% | 57.6% | Calibrated |
| 2 | Fisher's exact | 1.16.3 | 0.821 | 39.8% | 89.0% | Miscalibrated |
| 3 | Scoary2 | 0.0.16 | 0.608 | 12.4% | 43.7% | Inflated |
| 4 | FaST-LMM (pyseer) | 1.4.2 | 0.528 | 7.8% | 24.2% | Inflated |

## Tier `smoke`

| Rank | Method | Version | Average precision | FPR (null pairs, p < 0.05) | Recall (BH q < 0.05) | Calibration |
|---|---|---|---|---|---|---|
| 1 | SimPhyNI | 3.0.0rc1 | 0.966 | 6.8% | 76.0% | Calibrated |
| 2 | Coinfinder | 1.2.1 | 0.907 | 28.0% | 74.0% | Miscalibrated |
| 3 | Fisher's exact | 1.16.3 | 0.896 | 42.4% | 92.0% | Miscalibrated |
| 4 | Scoary2 | 0.0.16 | 0.815 | 11.0% | 62.0% | Inflated |
| 5 | Goldfinder (Coinfinder score) | b24da4208c9d | 0.81 | 76.8% | 48.0% | Miscalibrated |
| 6 | treeWAS Terminal | f44fe94e394d | 0.77 | 23.2% | 28.0% | Miscalibrated |
| 7 | treeWAS Subsequent | f44fe94e394d | 0.735 | 30.0% | 28.0% | Miscalibrated |
| 8 | treeWAS Simultaneous | f44fe94e394d | 0.709 | 16.8% | 26.0% | Miscalibrated |
| 9 | Goldfinder (subsequent) | b24da4208c9d | 0.706 | 62.4% | 42.0% | Miscalibrated |
| 10 | Goldfinder (terminal) | b24da4208c9d | 0.698 | 55.6% | 38.0% | Miscalibrated |
| 11 | FaST-LMM (pyseer) | 1.4.2 | 0.595 | 12.0% | 26.0% | Inflated |
| 12 | Goldfinder | b24da4208c9d | 0.559 | 0.0% | 12.0% | Calibrated |

Methods are ranked by **average precision**: the area under the precision-recall curve when pairs are ordered by p-value, averaged over datasets with a planted effect. A pair counts as a hit only if it is truly associated and the sign is right. **FPR** is the share of independent pairs with p < 0.05, pooled over all datasets (a calibrated test gives 5%). **Recall** is the share of planted pairs called at Benjamini-Hochberg q < 0.05. **Calibration** compares the FPR with α = 0.05: up to 1.5× α is Calibrated, up to 3× is Inflated, and anything above that is Miscalibrated. All other metrics are in the per-dataset score files; see [METRICS.md](METRICS.md).
