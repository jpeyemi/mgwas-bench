# Coinfinder on Apple Silicon (native build)

bioconda ships Coinfinder only for linux-64 and osx-64, and osx-64 binaries can't run on an
Apple Silicon Mac without Rosetta. The full tier was run locally with a native arm64 build of the
same release, **Coinfinder 1.2.1**, because Coinfinder jobs on Sherlock were repeatedly cancelled
by the system (see `methods/coinfinder/method.yaml`).

`conda-explicit.txt` is the exact package list of that environment, made with
`conda list --explicit`. It has R 4.4.3, phytools 2.5-2, caper 1.0.4, future 1.82, boost 1.92,
clang 21 and llvm-openmp. `r-flock` 0.7 came from CRAN.

## How it was built

1. Create the environment: `conda create -p <prefix> --file conda-explicit.txt`
   (or, from scratch: conda-forge `cxx-compiler cmake libboost-devel llvm-openmp` plus the R
   dependencies from the bioconda recipe, on R ≥ 4.3).
2. Install flock from CRAN: `<prefix>/bin/Rscript -e 'install.packages("flock", repos="https://cloud.r-project.org")'`.
3. Download the Coinfinder 1.2.1 source (github.com/fwhelan/coinfinder, tag v1.2.1). In
   `CMakeLists.txt`, set `Boost_USE_STATIC_LIBS OFF` and drop the `system` Boost component
   (it's header-only in recent Boost).
4. Build:
   `cmake -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_INSTALL_PREFIX=<prefix> . && make && make install`
5. Copy `coinfind-code/*.R` and `coinfind-code/*.py` into `<prefix>/bin/coinfind-code/`.

Run the benchmark with this environment:

```bash
python -m bench run coinfinder --tier full --threads 8 --prefix <prefix>
```

**Equivalence with the bioconda Linux build.** On `msprime_0/es0` (3,600 pairs), the native run
and the bioconda run on Sherlock gave bit-identical p-values and identical directions for every
pair. The scores on both smoke datasets also match. The native build took 7.6 min (3,241 CPU-s at
8 threads) against 2.4 h (66,486 CPU-s) on Sherlock.
