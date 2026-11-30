# Member A neighbourhood crime analysis

This package covers data preparation, descriptive and diagnostic analysis, one predictive model,
visualization, interpretation, limitations and reproducible documentation for the group checklist.

## Main results

This analysis provides neighbourhood context for the Schools and Their Communities project. Across 158 Toronto neighbourhoods, the assault-based and hate-crime indicators capture partly different patterns: their Spearman correlation is 0.308, and 18 neighbourhoods appear in both top-40 sets. A simple model predicts 2025 assault rates from the preceding year, but does not improve on carrying the previous rate forward. These results support contextual discussion and further school-level analysis, rather than automatic school selection.

## Environment and run order

Tested with Python 3.12.14. Use Python 3.12 and the pinned dependencies for the tested environment.
From this folder:

```bash
python -m pip install -r requirements.txt
python clean_and_rank.py
python analyze_A.py
python build_report.py
```

clean_and_rank.py needs only the standard library. analyze_A.py needs the analysis packages.
build_report.py needs python-docx and regenerates the report, notes and README from calculated results.
Alternatively open analysis_A.ipynb from this folder and run its cells in order after installing requirements.
The notebook shares the same scripts; it is not a second independently maintained implementation.

## Member B handoff

Use output/neighbourhood_rankings.csv. The reviewed handoff CSV is unchanged in this package.
There are 158 unique official neighbourhood IDs. IDs are not consecutive and reach 174.
The agreed first six fields remain:

| Field | Meaning |
| --- | --- |
| neighbourhood_id | Official numeric neighbourhood key |
| neighbourhood_name | Canonical neighbourhood name |
| rank_violence | Descending competition rank of violence_raw |
| rank_hate_crime | Descending competition rank of hate_crime_raw |
| violence_raw | Mean annual assault rate per 100,000 residents in 2023-2025 |
| hate_crime_raw | Mean annual unique occurrence-year hate-event rate per 100,000 in 2023-2025 |

Rank 1 means highest observed rate. Keep the two indicators separate. The raw fields are rates, not counts.
Do not include extra analysis columns in a combined score without an explicit analytical justification.
Member B can use pandas merge with validate='many_to_one' and inspect an indicator column for unmatched rows.
No actual merge with school data has been performed in this package.

## Checklist coverage

| Item | Evidence |
| --- | --- |
| Data Preparation | clean_and_rank.py; cleaning_README.md; output/cleaning_audit.json |
| Descriptive | analysis_output/descriptive_statistics.csv; top10 CSVs |
| Diagnostic | diagnostic_correlations.csv; ranking_sensitivity.csv; overlapping_top40_neighbourhoods.csv |
| Predictive | analyze_A.py; model_input.csv; model_metrics.csv; predictions_2025.csv; model_parameters.json |
| Visualization | analysis_output/figures: four PNG and four SVG charts |
| Interpretation | report_section_A.md and editable Word report |
| Limitations | report_section_A.md; notes_A.md; cleaning_README.md |
| README | This file with environment, execution and interface documentation |

## Model protocol

The sole learned model is one-lag ordinary least squares with an intercept.
Training targets: 2015-2024, 1,580 rows. Final held-out target: 2025, 158 rows.
Historical checks test 2022, 2023 and 2024 with training restricted to preceding target years.
The persistence baseline predicts the previous observed annual rate. The final OLS model does not beat it.
No tuning, neighbourhood ID predictors, target-year aggregates, rounding before fitting or clipping is used.
Metrics are MAE, RMSE and R squared; MAE/RMSE are rate points per 100,000, not counts or percentages.
All years come from a retrospectively revised snapshot, so this is not a historical real-time backtest.

## Files

- Two original CSV snapshots: unchanged, hashes recorded in output/cleaning_audit.json.
- output/: the original reviewed cleaned tables and interface.
- analyze_A.py: readable analysis and model code; creates analysis_output/.
- analysis_A.ipynb: notebook entry point to the same scripts.
- build_report.py: creates the editable Word report and report_section_A.md from results.
- analysis_output/: statistics, sensitivity checks, model input, predictions, metrics and software versions.
- analysis_output/figures/: top-ten bars, distributions, rate association and prediction diagnostics.
- report_section_A.md: English section for group integration, with figures and source links.
- Xiaowu_Wu_Neighbourhood_Crime_Report.docx: editable report.
- notes_A.md: decisions and evidence mapped to all eight checklist items.
- cleaning_README.md: original cleaning and ranking documentation, preserved.

The official geographic boundary file was not supplied; this package contains statistical charts.
For full source definitions, exclusions and denominator derivation, see cleaning_README.md.
For source citations and limitations, see the report. No school-level outcomes or theatre program effects are estimated.
