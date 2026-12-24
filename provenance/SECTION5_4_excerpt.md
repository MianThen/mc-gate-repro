# Excerpt — SECTION5_4_budget.md

Quoted declaration sites from the manuscript (frozen tag results-freeze-1.49).
The package does not ship the manuscript text; these excerpts exist so that the
provenance checks can resolve `basis` declarations without it.

---

Two run families sit outside this enumeration and are not counted in it. The analytic handover sweep
behind §6.1 is not a Monte Carlo run at all (it solves $\tau_{\mathrm{dsr}}=\tau_{\mathrm{bh}}$ on a grid
of correlation levels), so it costs nothing in replications. The binding-track probe behind §6.2 is a
Monte Carlo family — a sweep of the correlation axis at fixed $T$ and $N$ — and its replication counts
are recorded per cell in the archived track: 2,000 throughout, with two straddling cells re-run at
3,000. Neither family enters the 680, and the split above is exactly what the configuration declares.

One further family sits outside the enumeration: an off-grid scan archived as `summary_p2.csv` and its
JSONL twin `aggregates_p2.jsonl` (87 rows, runs A-D). It is a Monte Carlo run that steps off the grid
on purpose. Run A scans seven correlation values per $T$, anchored at the handover crossing, at
$q=0.05$ and 4,000 replications; run B scans eight levels of $q\in\{0.02,\dots,0.3\}$ at $\rho=0.3$
for $S\in\{0,1.2,1.8\}$ and $T\in\{20,100\}$ at 2,000; runs C and D add signal-bearing scans at
2,000. Its rows carry cell identifiers in the 9,000s, outside the grid's 0-679 range, so no cell of
this family is counted in Table 5.4.1, and each row records its own replication count. Run A is the
input to the transition-width fit in §6.1; the per-replication crossing locations behind that fit
are not retained (§5.5.7).
