# MC-gate reproduction package

Supporting artifacts for the article *Which threshold binds where: a Monte Carlo
evaluation of two multiplicity corrections for strategy selection*.

This package contains the source of the gate implementation, the frozen run
configuration, the aggregation tables, the verification harness and the number
ledger. **It does not contain the manuscript text.**

## Frozen configuration identity

| Field | Value |
|---|---|
| Grid | `mc_gate_core_v1` |
| Cells | **680** = 421 x 1000 reps + 214 x 2000 reps + 45 x 8000 reps |
| File | `configs/mc/mc_gate_core_v1.json` |
| SHA-256 | `80a94f238d93dc6709fdd760d2546a8639afc3fb69f13c079b59c80f238066a8` |

Every reported count is tied to this configuration. A different cell count means
a different experiment, not a different reading of this one.

## Two levels of reproduction

**Level 1 - from the shipped tables (self-contained).** All derived quantities in
the article (thresholds, handover locations, ratios, cross-design-point
intervals) are recomputed from the files in `results/` by the scripts in
`scripts/`. No compilation is needed. Run these commands from the package root.

```
# summary_p2.csv, the input to the probit fit, ships in scripts/.
python3 scripts/mc_gate_reps_table.py --check 421 214 45   # expect CHECK_OK
python3 scripts/p2_probit_fit.py                          # expect PROBIT_FIT_OK 1
python3 scripts/df_audit.py                               # degrees-of-freedom audit
python3 scripts/band_limit_audit.py                       # |band| upper bounds
```

**Level 2 - rebuild the binaries.** The gate sources are shipped in `src/` and the
probe harness in `harness/`. Rebuilding requires the surrounding C++ engine, which
is not vendored here; build them inside the parent repository at the frozen tag and
link against `performance_analytics`.

## Layout

```
src/include/     gate headers (decision rule, DGP, RNG, panel, thresholds)
src/apps/        gate executables (full grid, FPR, power, retry, truth check)
harness/         cross-machine and state probes used in the verification section
configs/         frozen grid configuration and cell list
scripts/         recomputation and audit scripts (Level 1)
results/         aggregation tables, logs and probe outputs
provenance/      number ledger (PAPER_NUMBERS.md) and artifact provenance
```

## Provenance chain

1. `configs/mc/mc_gate_core_v1.json` fixes the 680 cells.
2. The gate executables in `src/apps/` produce per-cell records.
3. The aggregation scripts in `scripts/` turn records into the tables in `results/`.
4. `provenance/PAPER_NUMBERS.md` maps each number printed in the article to the
   table, log or script that produces it.
5. `MANIFEST.csv` lists every file with its SHA-256, so the package can be verified
   against the archived record.

## What is not here

The manuscript sources (LaTeX, markdown, PDF) are not part of this package. They
are submitted separately to the journal.

## License

Code: MIT. Result tables, logs and the number ledger: CC BY 4.0. See `LICENSE`.

## Contact

Zhiliang Tang, ORCID 0009-0006-7124-7870.
