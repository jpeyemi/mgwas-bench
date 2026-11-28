# Semi-synthetic interacting traits on real pangenomes

The `panx-*` tiers test methods on data that keep real pangenome structure. **Trait A is a real
accessory gene** on its real PanX tree. **Trait B is simulated along A's evolutionary history**, with
gain and loss rates that depend on A's state. This is a *plasmode* design: real data with a planted
truth (Mehta et al. 2004; Gadbury et al. 2008; Franklin et al. 2014). Code: `bench/plasmode.py`
(generator), `bench/panx.py` (datasets), `bench/validate_panx.py` (realism checks).

## Why not simulate both traits?

Every published generator for this problem simulates both traits from a homogeneous model:

- Pagel's dependent model (1994).
- treeWAS (Collins & Didelot 2018): association factor in a 4-state genotype–phenotype matrix.
- Evolink (Yang & Jiang 2023).
- The SimPhyNI paper (Balogun et al. 2026): 4-state CTMC with a target stationary odds ratio.

Those traits are "too clean": no clade-specific rate shifts, no lineage restriction, no co-transfer,
and prevalence, homoplasy and phylogenetic signal aren't guaranteed to match real genes.

Other designs fall short in other ways:

| Design | Used by | Limitation |
|---|---|---|
| Event counts from Fitch parsimony, placed in proportion to branch length | treeWAS null, Goldfinder null | Ignores state dependence, so it's awkward for interactions |
| Perturbing real tip patterns | hogwash (Saund & Snitkin 2020) | Not an evolutionary process |
| Whole-pangenome simulators | Zombi, infinitely-many-genes (Baumdicker et al. 2012), SimBac | No gene–gene selection |

Coinfinder and Goldfinder were not benchmarked against a simulated ground truth.

## The generator

1. **Fit each real gene** with a Mk2 (F81) model (π, Λ) on its tree, by grid ML
   (`phylosim.fit_mk2_grid`). This engine is deliberately independent of SimPhyNI, which fits its
   null from its own ancestral state reconstruction (a custom method derived from PastML); sharing
   an estimator would favour SimPhyNI.
2. **Draw a stochastic map of A** (Nielsen 2002; Huelsenbeck et al. 2003) given its real tip states:
   - Pruning likelihoods, then node states sampled top-down.
   - Each branch's path given its endpoints, by uniformisation at rate Λ. For two states every
     virtual event redraws the state from π, so the path is an exact truncated-Poisson count plus
     uniform times.
   - Each replicate uses a fresh map, so reconstruction uncertainty is propagated rather than fixed
     to one reconstruction.
3. **Simulate B along A's map.** B's rates come from a donor gene's fit (π_B, Λ_B). In regime
   a ∈ {0, 1}, gain = Λ_B·s_a and loss = Λ_B·(1 − s_a), with:
   - logit(s₁) − logit(s₀) = ψ, the conditional log odds ratio. ψ = 2·I·ln 10 matches the
     paper's interaction strength I.
   - (1 − f₁)·s₀ + f₁·s₁ = π_B, where f₁ is the share of tree length A spends present on this map.
     This keeps B's expected prevalence at the donor's.
   - B's total rate stays Λ_B in both regimes. B is resampled until its prevalence is 5–95%.
4. **ψ = 0 gives exact nulls with a realistic A.** This is the main advantage over joint simulation.

## Pair classes and tiers

| Tier | Pair classes (per species) | Truth |
|---|---|---|
| `panx-plasmode` | I = ±0.25, ±0.5, ±1 (20 pairs each); 240 nulls (ψ = 0) | sign of I; null 0 |
| `panx-cogain` | At each gain of A on the map, B is also gained with p = 0.5 or 0.9 (60 each; ψ = 0 otherwise); 240 nulls | co-gained pairs are **confounders (truth 0)**: physically linked genes (operon / mobile-element co-transfer; Hall et al. 2021) are gained together because of where they sit, not because of epistasis, so a good method should not flag them, especially when A has few evolutionary events |
| `panx-hardnull` | All null, 120 of each: **clade_shift** (B's rate ×10 inside a random clade); **burst** (B's rate ×10 below one of A's gain branches: a rate shift co-located with A's gain but independent of A's state); **restricted** (B absent at the root and gained only inside 1–2 random clades) | 0 |
| `panx-joint` | Both traits from the 4-state CTMC of the SimPhyNI paper (`phylosim.simulate_pairs`, conditional-F81 form, exactly independent at I = 0) with real genes' fitted rates, on the same trees | control |

The data come from 11 PanX species (Ding, Baumdicker & Neher 2018): the paper's real-tree set, each
tree midpoint-rooted and ≤ 500 tips. Only accessory genes present in 5–95% of tips are used.
*B. pertussis* has only 81 such genes, so real genes are reused as trait A there.

Every pair records:
- A's number of changes on the map and its Fitch changes;
- both prevalences;
- the donor gene;
- the realised tip log odds ratio.

Recall is also reported per stratum. Strata follow the classes above: interaction level or co-gain
probability for associated pairs, and null or hard-null type for null pairs.

## Validation

[generator_validation.md](generator_validation.md) has the per-species tables (`python -m
bench.validate_panx`). Pooled over the 11 species, clumping is measured as Fitch changes per
minority-state tip (≈0 means confined to one clade):

| Partner genes | 10% | 25% | 50% | 75% | 90% |
|---|---|---|---|---|---|
| Real accessory genes | 0.09 | 0.18 | 0.39 | 0.59 | 0.75 |
| Plasmode nulls | 0.13 | 0.26 | 0.39 | 0.56 | 0.71 |
| Hard null, lineage-restricted | 0.03 | 0.06 | 0.12 | 0.22 | 0.39 |

Plasmode partners match real genes at the median and upper quartile but lack the clumped,
lineage-restricted tail. A homogeneous Mk model can't produce it, and the `restricted` hard nulls
supply it.

Plasmode null pairs have tip log odds ratios centred on 0. Their spread is narrower than random
real × real pairs. That's partly real biology (genuinely linked genes) and partly the remaining
realism gap in B.

## Known limitations

- **B is still Mk.** Real genes move by HGT and have rate heterogeneity across clades and genes.
  The hard-null tier probes this; it doesn't remove it.
- **A → B dependence is one-directional,** while the methods test symmetrically. The joint tier is
  the reciprocal control.
- **The realised effect shrinks** when A changes rarely or B's relaxation time is long (Uyeda et al.
  2018), so recall should be read alongside the recorded A changes and tip odds ratio.
- **Matching to the donor's prevalence is in expectation only.** The 5–95% filter slightly favours
  less clumped donors.

## References

- Pagel M (1994) Proc R Soc B 255:37. doi:10.1098/rspb.1994.0006
- Collins C, Didelot X (2018) PLoS Comput Biol 14:e1005958. doi:10.1371/journal.pcbi.1005958
- Balogun IO, Mancuso CP, Lieberman TD (2026) Microbial Genomics 12(7). doi:10.1099/mgen.0.001791
- Yang Y, Jiang X (2023) Bioinformatics 39:btad215. doi:10.1093/bioinformatics/btad215
- Saund K, Snitkin ES (2020) Microbial Genomics 6(11). doi:10.1099/mgen.0.000469
- Whelan FJ, Rusilowicz M, McInerney JO (2020) Microbial Genomics 6:e000338. doi:10.1099/mgen.0.000338
- Gavriilidou A et al. (2024) bioRxiv. doi:10.1101/2024.04.29.591652
- Hall RJ et al. (2021) Microbial Genomics. doi:10.1099/mgen.0.000650
- Davín AA et al. (2020) Bioinformatics (Zombi). doi:10.1093/bioinformatics/btz710
- Baumdicker F, Hess WR, Pfaffelhuber P (2012) GBE 4:443. doi:10.1093/gbe/evs016
- Ding W, Baumdicker F, Neher RA (2018) NAR 46:e5 (PanX).
- Nielsen R (2002) Syst Biol 51:729. doi:10.1080/10635150290102393
- Huelsenbeck JP, Nielsen R, Bollback JP (2003) Syst Biol 52:131. doi:10.1080/10635150390192780
- Maddison WP, FitzJohn RG (2015) Syst Biol 64:127.
- Boyko JD, Beaulieu JM (2023) Syst Biol 72:476.
- Uyeda JC et al. (2018) Syst Biol 67:1091.
- Mehta T, Tanik M, Allison DB (2004) Nat Genet 36:943.
- Gadbury GL et al. (2008) PLoS Genet 4:e1000098. doi:10.1371/journal.pgen.1000098
- Franklin JM et al. (2014) Comput Stat Data Anal 72:219.
