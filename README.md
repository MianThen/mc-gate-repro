# MC-gate reproduction package

Supporting artifacts for the article *Which threshold binds where: a Monte Carlo
evaluation of two multiplicity corrections for strategy selection*.

This package contains the source of the gate implementation, the frozen run
configuration, the aggregation tables, the verification harness and the number
ledger. **It does not contain the manuscript text.**

Package version v1.1 (version DOI `10.5281/zenodo.25602211`; git tag `v1.1`).
It supersedes `v1.0-submission` (DOI `10.5281/zenodo.25443230`): it adds the
archived off-grid run record
`results/aggregates_p2.jsonl` and the other files of the twelve-file data set of
the article's §7.6, drops the superseded `rho_strip_2000` table (with its log),
ships the provenance checkers in `scripts/`, and ships in `provenance/` the
declaration excerpts and archived grid records those checkers need.

## Frozen configuration identity

| Field | Value |
|---|---|
| Grid | `mc_gate_core_v1` |
| Cells | **680** = 421 x 1000 reps + 214 x 2000 reps + 45 x 8000 reps |
| File | `configs/mc/mc_gate_core_v1.json` |
| SHA-256 | `80a94f238d93dc6709fdd760d2546a8639afc3fb69f13c079b59c80f238066a8` |

Every count from the 680-cell grid is tied to this configuration. A different cell
count means a different experiment, not a different reading of this one. Counts from
the off-grid follow-up runs (A-D) and from the hand-built tables have their own
records and are not tied to this file; the article's §7.6 prints how many artefacts
lack a generator (5 hand-built gaps, 2 unbound measured ranges, 1 derived quantity).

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
results/         aggregation tables, logs and probe outputs (12 data files)
provenance/      number ledger (PAPER_NUMBERS.md), declaration excerpts
                 (SECTION2_excerpt.md, SECTION5_4_excerpt.md,
                 SECTION7_excerpt.md, RESULTS6_PRECHECK.md, P4_2_results.md,
                 CLAIM_EVIDENCE_MATRIX.md) and two archived grid records
                 (grid_run_records/; not counted in the 12 data files of §7.6)
```

## Provenance chain

1. `configs/mc/mc_gate_core_v1.json` fixes the 680 cells.
2. The gate executables in `src/apps/` produce per-cell records.
3. The aggregation scripts in `scripts/` turn the grid's per-cell records into the
   tables in `results/`. Three further artefact families sit outside that chain and
   are named here explicitly: the handover sweep (`rho_star.csv`, `q_star.csv`,
   `band.csv`, produced by `scripts/p1_handoff.py`); the binding-track probe
   (`tau_binding_track.csv`, which has no generator script in this package - one of
   the 5 hand-built gaps); and the off-grid p2 follow-up runs A-D (`summary_p2.csv`
   in `results/` and `scripts/`, 4,000/2,000 replications, cell ids in the 9000s).
4. `provenance/PAPER_NUMBERS.md` maps every number printed in the article to the
   table, log or script that produces it where one exists. It does not cover all of
   them: the article's §7.6 reports the exceptions - 5 hand-built gaps with no
   generator script, 2 unbound measured ranges (the transition widths of §6.1), and
   1 derived quantity (§6.5's thresholds, from the closed forms of §3).
   `PROVENANCE_OK 1` in the checker output means there is no *undeclared* gap; it does
   not mean the declared gaps are closed - the 5 hand-built gaps remain.
5. `MANIFEST.csv` lists every file with its SHA-256, so the package can be verified
   against the archived record.

## What runs where (split table)

The analysis directory holds 32 Python scripts plus the `summary_p2.csv` copy in
`scripts/`. Classified by what a reader needs in order to run them (measured on
the 1.43 release tree in a package-equivalent directory carrying only
`configs/`, `results/`, `scripts/`, `provenance/` and this README - no
manuscript sources):

| class | n | files |
|---|---|---|
| runs on the shipped data, stdlib only, and checks a target | 11 | `mc_gate_reps_table.py`, `p2_probit_fit.py`, `df_audit.py`, `band_limit_audit.py`, `arith_check.py`, `guard_retired_constants.py`, `gate_roots.py`, `audit_band_csv.py`, `provenance_table.py`, `provenance_keyset.py`, `assert_table_binding.py` |
| runs but has no target in the package (vacuous pass) | 2 | `assert_pdf_text.py` (0 PDFs present), `table_inventory.py` (0 tables present) |
| needs a third-party library (numpy / scipy / matplotlib) | 7 | `fig_roots.py`, `p1_handoff.py`, `p2_plots.py`, `p3_plots.py`, `p4_2_block_bootstrap.py`, `p4_3_shrinkage.py`, `p4_4_blocks.py` |
| needs the manuscript sources or the release git tree | 12 | `assert_figures.py`, `assert_md2tex_soft.py`, `check_band_thresholds.py`, `check_design_section.py`, `check_freshness.py`, `check_p2_closures.py`, `check_phase6_metadata.py`, `check_section_status.py`, `claim_matrix_check.py`, `md2tex.py`, `refresh_anchors.py`, `repo_guard.py` |

Reconciliation with the 2026-12-20 split ("4 data-side / 29 manuscript-side", 33
files): the old 33 counted the `summary_p2.csv` data copy, so the script total is 32.
The old 4 were the four Level-1 commands only; the other seven stdlib scripts and
checkers (`arith_check.py`, `guard_retired_constants.py`, `gate_roots.py`,
`audit_band_csv.py`, `provenance_table.py`, `provenance_keyset.py`,
`assert_table_binding.py`) and the two vacuous ones (`assert_pdf_text.py`,
`table_inventory.py`) had been lumped into 29. The old 29 therefore = 7 third-party +
12 manuscript/tree + 2 vacuous + 7 stdlib + the `summary_p2.csv` copy.

`provenance_table.py`, `provenance_keyset.py` and `assert_table_binding.py` also
pass their `--selftest` entry point in-package (rc=0). `check_freshness.py --tag
<ref>` runs in the release git tree only; it reports `NOCHECK` (rc=2) when the
tag or the git history is absent.

`summary_p2.csv` appears twice with the same SHA-256: `results/summary_p2.csv`
(one of the 8 archived data products counted in §7.6) and `scripts/summary_p2.csv`
(the copy `p2_probit_fit.py` reads); the MANIFEST lists both paths.

## What is not here

The manuscript sources (LaTeX, markdown, PDF) are not part of this package. They
are submitted separately to the journal.

## License

Code: MIT. Result tables, logs and the number ledger: CC BY 4.0. See `LICENSE`.

## Contact

Zhiliang Tang, ORCID 0009-0006-7124-7870.
