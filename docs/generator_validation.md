# Generator validation (PanX tiers)

Clumping = Fitch changes per minority-state tip (≈0: confined to one clade; 1: maximally scattered). Percentiles 10 / 25 / 50 / 75 / 90. `real` is a random sample of the species' accessory genes; the synthetic rows are partner genes (trait B) from each class.

## All species pooled

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.09 / 0.18 / 0.39 / 0.59 / 0.75 |
| synthetic plasmode:null | 0.13 / 0.26 / 0.39 / 0.56 / 0.71 |
| synthetic hardnull:clade_shift | 0.15 / 0.27 / 0.43 / 0.59 / 0.75 |
| synthetic hardnull:burst | 0.15 / 0.28 / 0.43 / 0.59 / 0.73 |
| synthetic hardnull:restricted | 0.03 / 0.06 / 0.12 / 0.22 / 0.39 |

Tip log odds ratio: plasmode null -1.79 / -0.88 / -0.06 / 0.70 / 1.61; real × real -2.09 / -0.95 / 0.05 / 1.02 / 2.31.

## Bacillus subtilis (103 tips, 2439 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.16 / 0.24 / 0.36 / 0.50 / 0.68 |
| synthetic plasmode:null | 0.20 / 0.29 / 0.42 / 0.59 / 0.80 |
| synthetic hardnull:clade_shift | 0.15 / 0.25 / 0.43 / 0.63 / 0.80 |
| synthetic hardnull:burst | 0.24 / 0.33 / 0.50 / 0.70 / 0.80 |
| synthetic hardnull:restricted | 0.06 / 0.09 / 0.14 / 0.22 / 0.33 |

Tip log odds ratio, plasmode null pairs: -2.07 / -1.27 / -0.37 / 0.72 / 1.97; random real × real pairs: -2.04 / -0.96 / 0.51 / 1.84 / 3.38.

## Bordetella pertussis (500 tips, 81 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.03 / 0.26 / 0.62 / 0.85 / 0.91 |
| synthetic plasmode:null | 0.30 / 0.36 / 0.47 / 0.60 / 0.71 |
| synthetic hardnull:clade_shift | 0.32 / 0.39 / 0.49 / 0.61 / 0.67 |
| synthetic hardnull:burst | 0.29 / 0.37 / 0.47 / 0.59 / 0.67 |
| synthetic hardnull:restricted | 0.04 / 0.10 / 0.26 / 0.40 / 0.52 |

Tip log odds ratio, plasmode null pairs: -0.87 / -0.40 / 0.00 / 0.36 / 0.86; random real × real pairs: -1.45 / -0.42 / 0.06 / 0.60 / 4.42.

## Escherichia coli (500 tips, 4501 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.08 / 0.16 / 0.35 / 0.60 / 0.83 |
| synthetic plasmode:null | 0.11 / 0.19 / 0.41 / 0.61 / 0.69 |
| synthetic hardnull:clade_shift | 0.15 / 0.27 / 0.46 / 0.61 / 0.77 |
| synthetic hardnull:burst | 0.15 / 0.26 / 0.48 / 0.64 / 0.76 |
| synthetic hardnull:restricted | 0.02 / 0.04 / 0.11 / 0.25 / 0.59 |

Tip log odds ratio, plasmode null pairs: -1.82 / -0.78 / -0.11 / 0.61 / 1.53; random real × real pairs: -2.45 / -1.31 / -0.02 / 1.04 / 2.24.

## Helicobacter pylori (169 tips, 625 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.38 / 0.47 / 0.59 / 0.76 / 0.89 |
| synthetic plasmode:null | 0.40 / 0.51 / 0.62 / 0.77 / 0.89 |
| synthetic hardnull:clade_shift | 0.39 / 0.50 / 0.60 / 0.78 / 0.88 |
| synthetic hardnull:burst | 0.39 / 0.47 / 0.58 / 0.74 / 0.87 |
| synthetic hardnull:restricted | 0.07 / 0.08 / 0.17 / 0.29 / 0.45 |

Tip log odds ratio, plasmode null pairs: -1.16 / -0.61 / 0.09 / 0.71 / 1.23; random real × real pairs: -1.34 / -0.58 / 0.01 / 0.60 / 1.26.

## Klebsiella pneumoniae (500 tips, 3835 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.13 / 0.23 / 0.45 / 0.62 / 0.72 |
| synthetic plasmode:null | 0.15 / 0.25 / 0.35 / 0.45 / 0.55 |
| synthetic hardnull:clade_shift | 0.18 / 0.27 / 0.38 / 0.53 / 0.63 |
| synthetic hardnull:burst | 0.20 / 0.28 / 0.39 / 0.55 / 0.63 |
| synthetic hardnull:restricted | 0.02 / 0.03 / 0.06 / 0.13 / 0.23 |

Tip log odds ratio, plasmode null pairs: -1.87 / -1.11 / -0.18 / 0.53 / 1.57; random real × real pairs: -2.19 / -1.00 / -0.06 / 0.66 / 1.94.

## Listeria monocytogenes (137 tips, 1464 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.06 / 0.13 / 0.29 / 0.50 / 0.70 |
| synthetic plasmode:null | 0.06 / 0.17 / 0.29 / 0.40 / 0.60 |
| synthetic hardnull:clade_shift | 0.14 / 0.21 / 0.32 / 0.47 / 0.62 |
| synthetic hardnull:burst | 0.08 / 0.19 / 0.31 / 0.50 / 0.62 |
| synthetic hardnull:restricted | 0.06 / 0.08 / 0.11 / 0.14 / 0.23 |

Tip log odds ratio, plasmode null pairs: -2.04 / -1.09 / -0.17 / 1.28 / 2.64; random real × real pairs: -2.19 / -1.17 / 0.08 / 1.33 / 2.62.

## Mycobacterium tuberculosis (157 tips, 479 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.05 / 0.09 / 0.21 / 0.43 / 0.75 |
| synthetic plasmode:null | 0.14 / 0.25 / 0.39 / 0.59 / 0.80 |
| synthetic hardnull:clade_shift | 0.18 / 0.27 / 0.42 / 0.65 / 0.82 |
| synthetic hardnull:burst | 0.19 / 0.31 / 0.45 / 0.65 / 0.79 |
| synthetic hardnull:restricted | 0.06 / 0.08 / 0.15 / 0.28 / 0.47 |

Tip log odds ratio, plasmode null pairs: -1.76 / -0.94 / -0.00 / 1.01 / 2.32; random real × real pairs: -2.60 / -1.37 / -0.08 / 1.51 / 3.88.

## Pseudomonas aeruginosa (223 tips, 3405 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.21 / 0.35 / 0.53 / 0.67 / 0.86 |
| synthetic plasmode:null | 0.29 / 0.36 / 0.43 / 0.53 / 0.63 |
| synthetic hardnull:clade_shift | 0.27 / 0.36 / 0.50 / 0.60 / 0.70 |
| synthetic hardnull:burst | 0.32 / 0.39 / 0.48 / 0.59 / 0.67 |
| synthetic hardnull:restricted | 0.05 / 0.07 / 0.12 / 0.19 / 0.33 |

Tip log odds ratio, plasmode null pairs: -1.45 / -0.64 / 0.03 / 0.60 / 1.34; random real × real pairs: -1.26 / -0.54 / 0.22 / 0.82 / 1.57.

## Salmonella enterica (500 tips, 3140 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.07 / 0.11 / 0.21 / 0.45 / 0.63 |
| synthetic plasmode:null | 0.09 / 0.14 / 0.22 / 0.34 / 0.43 |
| synthetic hardnull:clade_shift | 0.09 / 0.12 / 0.21 / 0.33 / 0.42 |
| synthetic hardnull:burst | 0.10 / 0.15 / 0.25 / 0.36 / 0.52 |
| synthetic hardnull:restricted | 0.02 / 0.03 / 0.04 / 0.08 / 0.19 |

Tip log odds ratio, plasmode null pairs: -3.00 / -1.82 / -0.43 / 0.95 / 2.00; random real × real pairs: -2.65 / -1.40 / 0.09 / 1.47 / 2.79.

## Staphylococcus aureus (500 tips, 1384 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.06 / 0.10 / 0.25 / 0.47 / 0.63 |
| synthetic plasmode:null | 0.06 / 0.11 / 0.30 / 0.46 / 0.62 |
| synthetic hardnull:clade_shift | 0.07 / 0.15 / 0.35 / 0.52 / 0.66 |
| synthetic hardnull:burst | 0.06 / 0.10 / 0.30 / 0.47 / 0.58 |
| synthetic hardnull:restricted | 0.02 / 0.04 / 0.08 / 0.21 / 0.36 |

Tip log odds ratio, plasmode null pairs: -1.69 / -0.71 / 0.04 / 0.59 / 1.52; random real × real pairs: -2.11 / -0.99 / -0.07 / 0.77 / 1.73.

## Streptococcus pyogenes (125 tips, 1005 accessory genes)

| genes | clumping (10/25/50/75/90) |
|---|---|
| real | 0.18 / 0.33 / 0.50 / 0.66 / 0.88 |
| synthetic plasmode:null | 0.25 / 0.33 / 0.42 / 0.56 / 0.70 |
| synthetic hardnull:clade_shift | 0.31 / 0.40 / 0.53 / 0.67 / 0.79 |
| synthetic hardnull:burst | 0.28 / 0.36 / 0.47 / 0.58 / 0.70 |
| synthetic hardnull:restricted | 0.05 / 0.08 / 0.12 / 0.21 / 0.39 |

Tip log odds ratio, plasmode null pairs: -1.62 / -0.86 / 0.07 / 0.71 / 1.55; random real × real pairs: -1.90 / -0.95 / -0.06 / 0.93 / 1.82.

