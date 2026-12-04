# Post-election validation and ingestion loop

After election night, URL discovery is subordinate to verified coverage and
ingestion.  The recurring loop should prioritize, in order:

1. a first verified final source for an uncovered canonical jurisdiction;
2. a first verified precinct/reporting-unit artifact;
3. official or certified current-year results, preserving the publisher's exact
   status language;
4. reusable structured APIs or durable downloads;
5. independent backup sources and unresolved geography.

Discovery leads remain candidates until authority, service area, election,
result status, reporting granularity, and artifact provenance are checked.
Aliases, redirects, and shared provider instances are deduplicated without
discarding independent backups.  A candidate or changed page does not establish
coverage.

## Validation evidence

Each round appends one row to
`audit/post-election-validation-rounds.csv`.  Counts distinguish tested,
duplicate, and failed candidates from new verified jurisdiction coverage, new
precinct coverage, and new reusable ingest capability.  Material yield is
`material gains / evaluated candidates` for the available window; missing
100-round or 500-candidate denominators remain blank rather than estimated.

Provider adapters are promoted only after a real artifact is parsed and totals
or reporting-unit counts reconcile to an authoritative companion report.  A
successful fetch or text extraction alone is not supported ingest.  Failed
normalization trials are retained as evidence and blockers rather than converted
to coverage claims.

## Provisional cadence and thresholds

- validation and extraction: hourly while materially productive;
- targeted gap and certified-result discovery: daily through January 2027;
- broad nationwide discovery: at most weekly;
- known-endpoint monitoring outside election periods: monthly.

Material yield of at least 5% supports aggressive continuation; 1–5% supports
reduced broad discovery; below 1% over 500 consecutive evaluations supports
suspending broad discovery while retaining targeted gaps, unresolved units, and
independent backups.  These thresholds are provisional and never imply coverage
completion.
