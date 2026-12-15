# Day 21 — Groundwater Temporal Coverage & Reliability Screening

- Reports station/product-level unique observed-day coverage, missing calendar days, first/last date and calendar span.
- Reports monthly availability using each month's actual calendar length and the longest consecutive observed-day run.
- Duplicate same-day rows are counted but do not inflate unique-day coverage.
- Adds conservative descriptive coverage bands; fewer than 14 observed days is insufficient history.
- No imputation, station approval, automatic ranking or weather join is performed.
- Tests use synthetic timestamps; live NWDP station coverage remains unverified until a local CSV is supplied.

Run the existing local intake command and inspect the temporal reliability report once integrated.
