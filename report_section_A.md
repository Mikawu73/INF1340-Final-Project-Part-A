# Neighbourhood crime analysis

Xiaowu Wu | Member A | Schools and Their Communities

This analysis provides neighbourhood context for the Schools and Their Communities project. Across 158 Toronto neighbourhoods, the assault-based and hate-crime indicators capture partly different patterns: their Spearman correlation is 0.308, and 18 neighbourhoods appear in both top-40 sets. A simple model predicts 2025 assault rates from the preceding year, but does not improve on carrying the previous rate forward. These results support contextual discussion and further school-level analysis, rather than automatic school selection.

## Data Preparation

The two supplied Toronto Police Service snapshots were retained unchanged [1, 2]. The crime-rate table contains 158 neighbourhoods; the hate-crime table contains 2,041 unique events. Cleaning standardized neighbourhood IDs and names, parsed dates and numeric fields, trimmed whitespace, and standardized one bias label. No duplicate events were found. Unspecified bias labels were left unspecified.

The main indicators use 2023-2025. violence_raw is the arithmetic mean of annual ASSAULT_RATE values, an assault-based proxy rather than a comprehensive violence measure. hate_crime_raw is the mean of annual unique occurrence-year event counts divided by the corresponding resident population, multiplied by 100,000. Earlier populations were reconstructed from published count/rate pairs and checked for cross-category consistency; recovered 2025 values match the supplied population column.

Of 1,048 hate events occurring in 2023-2025, 1,040 have assignable neighbourhoods; eight are excluded from rankings and retained separately. All 158 neighbourhoods remain, including 11 with zero observed hate events. Upper outliers are flagged and retained. Descending competition ranks preserve ties; rank 1 means the highest observed rate. The CSV interface and original IDs are unchanged.

## Descriptive Analysis

| Indicator | Mean | Median | Interquartile range | Maximum |
| --- | --- | --- | --- | --- |
| Assault based rate | 763.28 | 644.94 | 459.46 to 913.61 | 3433.88 |
| Hate crime rate | 11.27 | 7.74 | 3.74 to 13.43 | 104.84 |

Both rate distributions have means above their medians, consistent with upper tails. Yonge-Bay Corridor has the highest assault-based indicator (3,433.88); University has the highest hate-crime indicator (104.84). These are mean annual rates per 100,000 residents. The table summarizes neighbourhoods with equal weight; its means are not population-weighted Toronto rates.

![Top ten rates](analysis_output/figures/01_top10_rates.png)

![Distributions](analysis_output/figures/02_distributions.png)

## Diagnostic Analysis

Spearman correlation between the two primary indicators is 0.308 (n = 158). Of 40 neighbourhoods in each top-ranked set, 18 overlap (45% of either set). Higher recorded assault rates therefore tend to accompany higher recorded hate-crime rates, while substantial differences remain. This association does not establish why events occur or whether one indicator causes the other.

Using 2025 population as a size proxy, correlation with three-year hate-event counts is 0.355; correlation with the mean annual hate-event rate is 0.029. This supports examining population-adjusted rates alongside counts, while neither establishes individual exposure or removes all differences in community context.

Sensitivity checks compare the primary hate ranking with counts, reporting-year rates, and 2025-only rates. Count-based ranks can include more than 40 neighbourhoods because ties are retained. The 2025-only ranking changes both the time window and the amount of event information, so its difference from the primary ranking is not a pure estimate of statistical uncertainty.

| Alternative hate ranking | Top set size | Overlap with primary 40 | Mean absolute rank change |
| --- | --- | --- | --- |
| Three year event count | 45 | 35 | 13.66 |
| Reporting year rate | 40 | 40 | 0.22 |
| 2025 only rate | 40 | 25 | 28.89 |

## Visualization

Four figures are supplied as PNG and SVG: top-ten rates, rate distributions, the assault/hate association, and held-out predictions with residuals. Rates are shown in their original units; figures display observed indicators without implying school-level outcomes.

![Assault and hate rate association](analysis_output/figures/03_assault_and_hate_rates.png)

## Predictive Analysis

One ordinary least squares model predicts each neighbourhood's annual assault rate from its previous calendar year's rate [3]. Training targets span 2015-2024 (1,580 neighbourhood-year rows); 2025 is held out (158 rows). All training target years precede the test year. The 2023-2025 summary rates, rankings, neighbourhood IDs and 2025 outcomes are excluded from the feature set.

The fitted equation is predicted rate = 46.363 + 0.955394 × previous annual rate. No hyperparameters were tuned and no predictions were clipped. Historical rolling checks for 2022-2024 refit the same model using only preceding target years; these diagnostics are reported separately from the final 2025 test.

MAE measures average absolute prediction error; RMSE places more weight on large errors. Both are in rate points per 100,000 residents, not event counts. R squared compares squared error against the observed test-year mean [4]. The persistence baseline simply uses each neighbourhood's previous annual rate.

| 2025 test method | MAE | RMSE | R squared |
| --- | --- | --- | --- |
| Lagged linear regression | 102.15 | 146.45 | 0.917 |
| Previous year baseline | 101.33 | 143.52 | 0.920 |

OLS test MAE is 102.15, compared with 101.33 for the baseline; RMSE is 146.45 versus 143.52. OLS is worse on both measures. Its R squared of 0.917 reflects substantial between-neighbourhood persistence and does not demonstrate improvement over the stronger baseline. Rolling checks are mixed: OLS has lower MAE in 2022-2024, but lower RMSE only in 2022. There is no consistent evidence of additional forecasting value from fitting this simple regression.

![Prediction diagnostics](analysis_output/figures/04_prediction_diagnostics.png)

## Interpretation

The two community indicators should remain separate when joined to school records. Their partial overlap suggests that relying on either alone would omit some neighbourhoods highlighted by the other. Counts indicate observed event volume; rates provide a resident-adjusted comparison. Neither should be treated as a direct measure of student need or as a school performance score.

For the next group stage, join on neighbourhood_id and interpret these community indicators alongside the school data and community knowledge. A high observed rate can prompt further discussion about program relevance, but this analysis does not establish that any school needs, would benefit from, or should receive a particular intervention. The model is a transparent analytical exercise and should not determine outreach priorities.

## Limitations

- Police-recorded events depend on reporting, verification and geographic assignment. Zero observed hate events do not imply no hate or discrimination. Eight recent events have no assignable community.

- Assault is a proxy for violence. Offence, event and victim units can differ across crime categories, and hate and assault measures may overlap; they must not be added as independent events.

- Resident populations do not measure visitors, commuters or school catchments. Earlier denominators were reconstructed from the same published file, not from an independent population source.

- Hate counts are sparse and rank positions can change with the chosen period. Occurrence-year records are conditional on the supplied reporting/verification cutoff; a lower recent count cannot by itself establish a real decline.

- Repeated observations concern the same neighbourhoods, with possible temporal and spatial dependence. The test assesses a later year in known communities, not unseen communities. No independent-sample significance tests or prediction intervals are claimed.

- All years come from one retrospectively revised snapshot. This holdout avoids direct target-year feature leakage but is not a real-time backtest using data frozen at each prediction date. The one-feature model omits changes in social conditions and cannot establish causality.

## Reproducibility

Run `python clean_and_rank.py`, then `python analyze_A.py`. The cleaned handoff remains in `output/neighbourhood_rankings.csv`. Analysis tables, per-community predictions, coefficients and metrics are in `analysis_output/`. See README.md for the full workflow.

## Sources

[1] Toronto Police Service. Neighbourhood Crime Rates Open Data. Supplied CSV snapshot. [Source](https://data.tps.ca/datasets/TorontoPS::neighbourhood-crime-rates-open-data/explore)

[2] Toronto Police Service. Hate Crimes Open Data. Supplied CSV snapshot. [Source](https://data.tps.ca/datasets/TorontoPS::hate-crimes-open-data/about)

[3] scikit-learn. LinearRegression documentation. Accessed November 30 2026. [Source](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LinearRegression.html)

[4] scikit-learn. Model evaluation and regression metrics. Accessed November 30 2026. [Source](https://scikit-learn.org/stable/modules/model_evaluation.html#regression-metrics)