# Excerpt — SECTION7_verification.md

Quoted declaration sites from the manuscript (frozen tag results-freeze-1.52).
The package does not ship the manuscript text; these excerpts exist so that the
provenance checks can resolve `basis` declarations without it.

---

> 来源标签同 §6：`derived` / `measured` / `consistency`。本节报的是**检查本身**，不是结果。
> 数字对 `PAPER_NUMBERS.md` 的 G 组（本节新增）与 `coverage_ac.csv`。

Artefact coverage is a third denominator, and the acceptance harness cannot see it: each archived
file is assigned a family mechanically from its key set — the column names of a CSV, the first-record
keys of a JSONL — and checked against the domain that declares that family: the configuration for the
grid, and the section that declares each off-grid family. the inventory covers the 12 data files in
`results/` — 8 archived data products, 2 run records and 2 superseded snapshots — separates the
files into 5 hand-built gaps and 0 unused files, with 2 measured ranges that no file backs, and
reports 1 derived quantity separately, excluded from the gap count. Two further archived grid
records are shipped in `provenance/grid_run_records/` and are not counted in this coverage total. Across the five
claim-carrying tables (6.1, 6.2, 6.5, 6.6 and 7.3), four carry a value binding that covers 50
printed cells, and the remaining one (6.5) is derived from equations (3.3) and (3.12) and is not
counted as a gap. Every one of those counts is printed by one of the two tools,
`provenance_table.py` and `assert_table_binding.py`, so a reader can recompute them from the
package instead of taking them on trust. The classification is a statement about traceability and
not a repair: the named gaps remain gaps, the two measured ranges are still unbound, and the
per-replication draws behind those ranges were not retained (§5.5.7).
