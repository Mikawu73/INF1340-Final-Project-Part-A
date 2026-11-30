# Member A notes and checklist

## Data Preparation
Evidence: clean_and_rank.py, cleaning_README.md, output/cleaning_audit.json.
Preserve the original snapshots and exact official neighbourhood IDs. Do not reindex 1 through 158.

## Descriptive
Evidence: analysis_output/descriptive_statistics.csv and top10_*.csv.
Summaries weight neighbourhoods equally; they are not population-weighted city rates.

## Diagnostic
Evidence: diagnostic_correlations.csv, ranking_sensitivity.csv and overlapping_top40_neighbourhoods.csv.
Spearman associations and sensitivity comparisons are descriptive. No causal or independent-sample significance claim.

## Predictive
Evidence: model_input.csv, model_metrics.csv, predictions_2025.csv and model_parameters.json.
One one-lag OLS model plus a persistence comparator. Train target years 2015-2024; test target year 2025.
The same specification is refit for 2022-2024 rolling diagnostics. No hyperparameter search.
OLS does not beat the 2025 persistence baseline. Keep this result in the report.
Do not use three-year means, 2025 ranks or the target year's rate as predictors.

## Visualization
Evidence: analysis_output/figures contains four PNGs and four SVGs.
No geographic geometry was supplied; these are statistical charts, not a neighbourhood boundary map.

## Interpretation
Evidence: report_section_A.md, Interpretation section.
Use indicators as community context; do not infer school-level need, individual risk or intervention effects.

## Limitations
Evidence: report_section_A.md, Limitations section.
Cover police reporting and verification, sparse counts, assault proxy, denominator limitations,
community-level aggregation, temporal/spatial dependence and retrospectively revised snapshots.
The hate annual grid is 2018-2025; eight older assignable events remain in the event table.

## README
Evidence: README.md contains environment, run order, file inventory and handoff directions.
The checklist supplied by the group leader is the acceptance basis; no additional original rubric was available.

## Member B handoff
Use output/neighbourhood_rankings.csv, unchanged from the reviewed package.
Primary fields: neighbourhood_id, neighbourhood_name, rank_violence, rank_hate_crime, violence_raw, hate_crime_raw.
The raw fields contain unranked mean annual rates, not event counts. Rank 1 means highest observed rate.
When joining schools to neighbourhoods, validate many-to-one cardinality and explicitly inspect unmatched IDs.
An actual school-table merge has not been performed because the school table is not part of this package.
