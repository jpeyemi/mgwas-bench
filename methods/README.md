# Methods

Each directory is one method. Adding a method means adding a directory with:

| File | Purpose |
|---|---|
| `method.yaml` | name, label, pinned `version`, `upstream` release source, `entry`, `variants`, threads, timeout |
| `env.yaml` | conda environment; the string `{version}` is replaced by the pinned version |
| `post_install.sh` | optional; run as `bash post_install.sh <env prefix> <version>` (e.g. installs from GitHub) |
| `run.py` / `run.R` | wrapper implementing the interface below |

## Interface

```
<entry> --tree tree.nwk --traits traits.csv --pairs pairs.csv --outdir OUT --threads N
```

- `tree.nwk`: rooted Newick, internal nodes named (`root`, `internal_<i>`), tips match the traits index.
- `traits.csv`: tips × traits, 0/1, first column is the tip name.
- `pairs.csv`: columns `trait1,trait2` — the pairs to test. Methods that test all pairs may do
  so and filter; methods that accept a pair list should use it.
- Write `OUT/results.csv` with columns `variant,trait1,trait2,pvalue,direction`.
  `direction` is +1 (co-occurrence / positive association), -1 (avoidance / negative), or 0 if
  the method does not give one. One run may emit several `variant`s (e.g. treeWAS scores).
  Return raw (unadjusted) p-values; the benchmark applies BH/BY itself.
- The pinned version is available as `$BENCH_METHOD_VERSION`.

## `upstream.source`

| source | fields | release feed |
|---|---|---|
| `pypi` | `package` | PyPI JSON API |
| `conda` | `channel`, `package` | anaconda.org API |
| `cran` | `package` | crandb |
| `github` | `repo` (owner/name), optional `tags: true` | GitHub releases (or tags) |

Parameters follow each tool's documented defaults or the settings used in the SimPhyNI paper
(Zenodo 10.5281/zenodo.20345400). Method authors are welcome to open a PR tuning their wrapper.
