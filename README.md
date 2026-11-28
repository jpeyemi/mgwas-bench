# mgwas-bench

A continuously updated benchmark of methods that test **associations between binary traits on a
phylogeny**, the microbial GWAS / gene co-occurrence setting. It reproduces the synthetic benchmark
of *High Precision Binary Trait Association on Phylogenetic Trees* (SimPhyNI; data and code:
[Zenodo 10.5281/zenodo.20345400](https://doi.org/10.5281/zenodo.20345400)). Each method is re-run
automatically when it publishes a new release.

- **Results:** [RESULTS.md](RESULTS.md) and the interactive site at <https://jpeyemi.github.io/mgwas-bench/> (built from `site/`).
- **Datasets and what good performance looks like:** [docs/DATASETS.md](docs/DATASETS.md).
- **Metrics:** [METRICS.md](METRICS.md). **PanX generator:** [docs/GENERATOR.md](docs/GENERATOR.md).
- **Methods and pinned versions:** [`methods/`](methods/).

| Method | Source of releases | Tiers |
|---|---|---|
| SimPhyNI | bioconda `simphyni` (3.0.0 installed from source until released) | smoke, quick, full |
| Scoary2 | PyPI `scoary-2` | smoke, quick, full |
| FaST-LMM via pyseer | GitHub `mgalardini/pyseer` tags | smoke, quick, full |
| Coinfinder | bioconda `coinfinder` (Linux / osx-64 only) | smoke, full (full tier run locally on a native arm64 build, bit-identical to bioconda; see [notes](methods/coinfinder/native-macos/README.md)) |
| GOLDfinder (4 scores) | GitHub `fbaumdicker/goldfinder` commits | smoke only (quick/full skipped: cost) |
| Fisher's exact (phylogeny-unaware reference) | PyPI `scipy` | smoke, quick, full |
| treeWAS (terminal / simultaneous / subsequent) | GitHub `caitiecollins/treeWAS` commits | smoke, full (on Sherlock) |

## How it stays current

```
check-releases.yml (weekly)  ──►  PR "Bump <method> to <version>"  (edits methods/<m>/method.yaml)
        │                                   │
        │                         ci.yml: smoke tier for <m>
        │                         benchmark.yml: quick tier for <m>, score table in the job summary
        ▼                                   │ merge
                                  benchmark.yml on main: quick tier, commits results/scores/
                                            │
                                  pages.yml: python -m bench report  ──►  GitHub Pages + RESULTS.md
```

Results are kept per version (`results/scores/<tier>/<method>@<version>.csv`), so the site shows
each method's history across releases. The full tier runs on Sherlock as sharded SLURM arrays and commits its scores back; see
[hpc/sherlock/README.md](hpc/sherlock/README.md).

## Data

`data/synthetic/<tree>/es<k>/` holds the paper's 66 synthetic datasets: 11 msprime trees of
500 tips × 6 effect sizes, each with 1,200 traits and 3,600 labelled pairs. They are converted
from the Zenodo archive, which is read in place with HTTP range requests, and stored as:

- `tree.nwk`: rooted, with internal nodes named exactly as the paper's pipeline named them.
- `traits.parquet`: one row per trait, tips bit-packed (41 KB vs 1.2 MB of CSV).
- `pairs.parquet`: truth, effect size, D-statistic and stratum, prevalences and log odds ratio.

The whole set is 8.8 MB, so it is versioned in git and checked against `data/manifest.json`
(`python -m bench data verify`). Methods still receive plain CSV.

## Running locally

```bash
python -m bench list                          # methods and pinned versions
python -m bench run fisher --tier smoke       # builds .envs/fisher-<v>, runs, scores
python -m bench run simphyni --tier quick --threads 8
python -m bench report                        # site/_build/index.html + RESULTS.md
python -m bench check-releases                # newer upstream versions?
pytest tests -q
```

The core needs Python ≥ 3.10 with numpy, pandas, pyarrow and pyyaml. Converting data from Zenodo
again also needs ete3. Method environments are built with conda, mamba or micromamba
(`BENCH_CONDA` picks one).

## Adding or tuning a method

Add `methods/<name>/` with a `method.yaml`, an `env.yaml` and a wrapper that follows the interface
in [methods/README.md](methods/README.md), then open a PR. CI runs the smoke tier. Wrappers use each
tool's documented defaults or the settings in the SimPhyNI paper, and method authors are invited
to propose better settings.
