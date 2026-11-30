# Member A: Toronto neighbourhood crime cleaning and rankings

## Main handoff

Use `output/neighbourhood_rankings.csv` to join to the school mapping on
`neighbourhood_id`. There is exactly one row per official neighbourhood (158 rows).
The first six columns match the group agreement. CSVs use UTF-8 with a BOM for Excel.
The table is sorted by `rank_violence`; `hate_crime_rankings.csv` is sorted by the
separate hate-crime ranking. There is deliberately no combined overall ranking.

## Ranking definitions

Analysis period: **2023, 2024 and 2025**. The supplied hate-crime snapshot contains
reported dates through 2025-12-31, with occurrence records in all 12 months of 2025.
These are complete calendar windows in the supplied snapshot, not a claim that
all crimes have been reported, verified or finalized. Later revisions remain possible.

| Required column | Definition |
| --- | --- |
| neighbourhood_id | Official HOOD_158, converted from padded text to integer; never renumbered. IDs are not a consecutive 1–158 sequence. |
| neighbourhood_name | Canonical name from the crime-rate input; checked against the hate-crime names after removing the numeric suffix. |
| rank_violence | Descending rank of violence_raw. 1 = highest observed assault-based indicator. |
| rank_hate_crime | Descending rank of hate_crime_raw. 1 = highest observed hate-crime rate. |
| violence_raw | Arithmetic mean of TPS ASSAULT_RATE_2023, ASSAULT_RATE_2024 and ASSAULT_RATE_2025, in events/offences per 100,000 residents per year as defined by the source. |
| hate_crime_raw | Mean of annual unique hate-event counts / annual resident population × 100,000 for 2023–2025, classified by OCCURRENCE_YEAR. |

**The violence indicator is an assault-based proxy, not a comprehensive measure
of violence.** Assault was selected as a transparent, directly supplied measure,
consistent with the group's example definition. Robbery and shooting mean annual
rates and their separate ranks are also included. These measures are not summed:
their event/offence/victim units can differ and their records can overlap.
Changing to a composite indicator would be a substantive change to the ranking.

Both primary indicators are **means of annual rates**, not the three-year total
per 100,000. `*_count_2023_2025` columns are three-year totals. Do not mix their units.
Ranks use competition ranking: 1, 2, 2, 4. Ties are retained; no rounding is applied
before ranking. Sort ties by official ID only for display. The top-quartile flags
use rank ≤ 40 and can contain more than 40 rows if a tie crosses the boundary.

## Population denominators

Only POPULATION_2025 is directly supplied as a population column. Earlier annual
population estimates are reconstructed from the same file's published count/rate
pairs: population = count × 100,000 / rate. The pipeline takes the median estimate
across all positive category pairs for each community/year and rounds to the
nearest resident. It requires category estimates to agree within 0.05 residents
and their median to be within 0.05 of an integer. The 2025 result must exactly
match the supplied POPULATION_2025. It is not an independent population source.

In this run, the maximum cross-category spread over 2014–2025 was approximately
0.00364 residents and every recovered 2025 denominator matched the supplied value.
The population field is explicitly labelled `population_derived_from_published_rates`.

## Cleaning decisions and observed results

- Original files are unchanged; their names and SHA-256 hashes are in `output/cleaning_audit.json`.
- Crime-rate file: 158 rows, 158 distinct valid IDs, 222 source columns, no blank cells.
  Numeric values were converted and checked for nonnegative, finite values.
  Count columns were required to contain integers; zero counts and rates were reconciled.
- Hate-crime file: 2,041 rows and 2,041 unique EVENT_UNIQUE_ID values. No duplicate
  events were found, so no records were deduplicated in this run. The script removes
  identical event repeats (ignoring OBJECTID) but stops on conflicting repeated events.
- All numeric hate-crime community IDs matched the 158-community reference.
  32 records had HOOD_158 = NSA and were retained in the cleaned event table, marked
  as unassignable, and copied to a separate exclusions file. They were not assigned
  to an invented neighbourhood or silently dropped. Eight fall in 2023–2025.
- 1,048 unique events occurred in 2023–2025; 1,040 have assignable neighbourhood IDs.
  The 158-community counts sum exactly to these 1,040 events.
- Leading zeros were removed from IDs, name suffixes were separated from canonical
  names, and 179 text cells had surrounding whitespace trimmed.
- `2Slgbtq+` was standardized to `2SLGBTQ+` in 49 bias-label cells. Multiple bias
  categories remain attached to the same event; events are never counted again
  for each bias category.
- Dates were parsed to ISO calendar dates and checked against their year columns.
  Source timestamps such as 04:00/05:00 were treated as representations of calendar
  dates, not used as incident time. Separate source time fields remain available.
  MULTIPLE_BIAS and ARREST_MADE were normalized to boolean values.
- Blank bias-category labels remain blank/unspecified. No demographic label is
  imputed, and a blank label is not automatically interpreted as a negative response.
- The complete 158-community reference was used when counting events. Eleven
  communities have zero observed hate events in the selected period and remain
  in the output with count/rate zero. This is an observed-event zero, not a claim
  that no hate or discrimination exists. Other missing values are empty CSV cells.
- Upper outliers are flagged with the 1.5×IQR rule (inclusive quartiles) and retained.
  High observed crime rates are the focus of the analysis; no evidence established
  that these observations were erroneous. See the audit for thresholds and IDs.

## Files

| File in output/ | Contents |
| --- | --- |
| neighbourhood_rankings.csv | Main interface table, all 158 neighbourhoods and both rankings. |
| violence_rankings.csv | Same complete table sorted by assault-based violence rank. |
| hate_crime_rankings.csv | Same complete table sorted by hate-crime rate rank. |
| neighbourhood_crime_cleaned.csv | Entire crime-rate file with parsed numeric values, lowercase columns and canonical interface fields. |
| neighbourhood_crime_annual_cleaned.csv | All nine categories in long community/year format, 2014–2025 (1,896 rows), with reconstructed population. |
| hate_crime_events_cleaned.csv | All 2,041 cleaned unique events, including unassignable events with flags. |
| hate_crime_events_excluded_from_rankings.csv | The 32 unassignable events and reasons. |
| hate_crime_neighbourhood_annual.csv | Complete 158×8 grid for 2018–2025, occurrence and reporting counts, rates and population (1,264 rows). |
| cleaning_audit.json | Input hashes, counts, transformation totals and validation checks. |

The handoff also contains `rank_robbery`, `rank_shooting`, a count-based hate rank,
reporting-year hate ranks and separate 2025-only ranks. Use these for sensitivity
checks; they do not replace the primary columns. Reporting-year results show the
effect of choosing police reporting year rather than occurrence year.

## Run

Python 3.10 or later; no external packages are required. Put the two original CSVs
beside `clean_and_rank.py`, then run:

```text
python clean_and_rank.py
```

The script expects one file matching each original dataset prefix. It recreates
its named output files and stops on conflicting event IDs, invalid numeric values,
invalid dates, unmatched community names or inconsistent population denominators.

## Interpretation limits

These are police-recorded events and source-specific offence/victim counts, not
all underlying crimes or a direct measure of school-level need. Rates depend on
reporting, verification, geographic assignment and resident denominators. Central
neighbourhoods also host visitors and commuters, so high rates per resident must
not be read as each resident's probability of victimization. Sparse hate counts
can produce unstable ranks. Crime and hate measures may overlap and should not be
added as independent events. The ranking cannot establish causality or identify
which individual students or demographic groups need an intervention.

The hate snapshot is selected through police reporting/verification and includes
some events with earlier occurrence dates. Occurrence-year results are therefore
conditional on the supplied snapshot and reporting cutoff. No data rows indicate
how many unreported or not-yet-verified events are absent.

## Source landing pages

- Toronto Police Service, Neighbourhood Crime Rates Open Data:
  https://data.tps.ca/datasets/TorontoPS::neighbourhood-crime-rates-open-data/explore
- Toronto Police Service, Hate Crimes Open Data:
  https://data.tps.ca/datasets/TorontoPS::hate-crimes-open-data/about

These outputs are the cleaning/ranking deliverable only; predictive models,
geographic maps and the final project report are not included at this stage.
