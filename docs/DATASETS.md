# Datasets and what good performance looks like

Each tier tests something different, so each has its own definition of a good method. The dashboard
shows the same explanations next to each leaderboard. Metric definitions are in
[METRICS.md](../METRICS.md), and the PanX generator is described in [GENERATOR.md](GENERATOR.md).

## The paper's synthetic benchmark

| Tier | What it contains | Refreshed |
|---|---|---|
| `full` | The 66 synthetic datasets of the SimPhyNI paper ([Zenodo 10.5281/zenodo.20345400](https://doi.org/10.5281/zenodo.20345400)), unchanged in content | On Sherlock / locally |
| `quick` | 4 of its trees × strengths 0, 0.5, 1, 2 × 800 pairs (100 / 100 / 600) | Every new release, on GitHub |
| `smoke` | 1 tree × strengths 0 and 2 × 150 pairs | Every change (CI) |

**What the data are.**
- 11 coalescent (msprime) trees of 500 tips × 6 interaction strengths (0, 0.15, 0.5, 0.7, 1, 2).
- Each dataset has 1,200 traits and 3,600 labelled pairs: 300 co-occurring, 300 avoiding and 3,000
  independent.
- Both traits of a pair are simulated together from a 4-state gain/loss model whose rates come from
  real *E. coli* genes.

**Good performance.**
- High average precision and recall, even at small interaction strengths.
- The share of independent pairs with p < 0.05 stays at or below 5%.
- At strength 0 there is nothing to find, so every call is a false positive.

## PanX semi-synthetic tiers

These use 11 real bacterial pangenomes from [PanX](https://pangenome.org) (≤ 500 strains each, their
real strain trees and accessory genes present in 5–95% of strains).

### `panx-plasmode`: real genes with planted partners

**What the data are.**
- Trait A is a real accessory gene.
- Its partner B is simulated along a sampled evolutionary history (stochastic map) of A. B gains
  and loses at rates that depend on whether A is present:
  - interaction I = ±0.25, ±0.5 or ±1, 20 pairs each per species;
  - I > 0: B prefers A; I < 0: B avoids A.
- 240 null pairs per species (I = 0) are exactly independent of a real gene.
- A keeps real clonal structure, lineage restriction and horizontal-transfer patterns, so this is
  the most realistic test of true associations in the benchmark.

**Good performance.**
- Rank true pairs above independent ones (high average precision).
- Don't push the null FPR above 5%.
- Recall at BH q < 0.05 is low for every calibrated method. Real gene histories carry few informative
  events, and the planted effect shrinks at the tips. A method that recalls much more is usually
  paying for it in false positives, so read recall together with FPR.

### `panx-cogain`: physically linked genes, a confounder

**What the data are.**
- Same genes and trees, but B is gained on the same branch as each gain of A with probability 0.5 or
  0.9, and otherwise evolves independently of A.
- This mimics genes in one operon or on one mobile element that are transferred together.
- Each species also has 240 independent pairs.

**Good performance: do not flag these pairs.**

> Genes that are physically linked are gained together because of where they sit, not because of
> epistasis. That makes them poor candidates for evolutionary association as a proxy for genetic
> interaction, and their co-location is a prime confounder of an association analysis. A good
> method should not call these pairs associated, especially when the pair rests on few evolutionary
> events.

Scoring and ranking:
- Co-gained pairs are scored as confounders, so every call on them is a false positive.
- The leaderboard ranks methods by the share of co-gained pairs flagged at BH q < 0.05 (lower is
  better).
- It also reports that share for pairs where trait A has ≤ 5 changes (Fitch), where a single shared
  gain is most of the evidence.
- The FPR column covers only the truly independent pairs.

### `panx-hardnull`: independent pairs built to fool methods

**What the data are.** All pairs are independent, but B has a feature that mimics association:

| Class | What B does |
|---|---|
| `clade_shift` | Its gain/loss rate jumps ×10 inside a random clade |
| `burst` | Its rate jumps ×10 below a branch where A was gained, without depending on A's state |
| `restricted` | It exists only in one or two clades (lineage-restricted, absent at the root) |

**Good performance.** About 5% of pairs with p < 0.05 in every class. Anything well above that means
the method is confounded by lineage or rate heterogeneity, which in real data produces false
associations. Ranked by FPR (lower is better).

### `panx-joint`: control

**What the data are.**
- Both traits are simulated together with the 4-state model of the SimPhyNI paper.
- They sit on the same 11 PanX trees, use real genes' fitted rates and the same interaction
  strengths as the plasmode tier.

**Good performance.** As for the paper's tiers. Comparing a method's results here with
`panx-plasmode` shows how much harder associations are to find when one gene has a real history.
