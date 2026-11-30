"""Build the editable report and companion notes from calculated results."""

from pathlib import Path
import json

import pandas as pd
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

BASE = Path(__file__).resolve().parent
OUT = BASE / "analysis_output"


def main():
    s = json.loads((OUT / "analysis_summary.json").read_text())
    descriptive = pd.read_csv(OUT / "descriptive_statistics.csv").set_index("indicator")
    diagnostic = pd.read_csv(OUT / "diagnostic_correlations.csv").set_index("comparison")
    sensitivity = pd.read_csv(OUT / "ranking_sensitivity.csv").set_index("alternative_rank")
    ols = s["holdout"]["lagged_ols"]
    baseline = s["holdout"]["previous_year_baseline"]
    coef = s["model"]
    top_v = pd.read_csv(OUT / "top10_violence.csv").iloc[0]
    top_h = pd.read_csv(OUT / "top10_hate_crime.csv").iloc[0]

    opening = (
        "This analysis provides neighbourhood context for the Schools and Their Communities project. "
        "Across 158 Toronto neighbourhoods, the assault-based and hate-crime indicators capture partly "
        f"different patterns: their Spearman correlation is {s['spearman_assault_hate']:.3f}, and "
        f"{s['overlapping_top40']} neighbourhoods appear in both top-40 sets. A simple model predicts "
        "2025 assault rates from the preceding year, but does not improve on carrying the previous rate forward. "
        "These results support contextual discussion and further school-level analysis, rather than automatic school selection.")
    preparation = [
        "The two supplied Toronto Police Service snapshots were retained unchanged [1, 2]. "
        "The crime-rate table contains 158 neighbourhoods; the hate-crime table contains 2,041 unique events. "
        "Cleaning standardized neighbourhood IDs and names, parsed dates and numeric fields, trimmed whitespace, "
        "and standardized one bias label. No duplicate events were found. Unspecified bias labels were left unspecified.",
        "The main indicators use 2023-2025. violence_raw is the arithmetic mean of annual ASSAULT_RATE values, "
        "an assault-based proxy rather than a comprehensive violence measure. hate_crime_raw is the mean of "
        "annual unique occurrence-year event counts divided by the corresponding resident population, multiplied "
        "by 100,000. Earlier populations were reconstructed from published count/rate pairs and checked for "
        "cross-category consistency; recovered 2025 values match the supplied population column.",
        "Of 1,048 hate events occurring in 2023-2025, 1,040 have assignable neighbourhoods; eight are excluded "
        "from rankings and retained separately. All 158 neighbourhoods remain, including 11 with zero observed "
        "hate events. Upper outliers are flagged and retained. Descending competition ranks preserve ties; "
        "rank 1 means the highest observed rate. The CSV interface and original IDs are unchanged."]
    description = (
        f"Both rate distributions have means above their medians, consistent with upper tails. "
        f"{top_v.neighbourhood_name} has the highest assault-based indicator ({top_v.violence_raw:,.2f}); "
        f"{top_h.neighbourhood_name} has the highest hate-crime indicator ({top_h.hate_crime_raw:,.2f}). "
        "These are mean annual rates per 100,000 residents. The table summarizes neighbourhoods with equal "
        "weight; its means are not population-weighted Toronto rates.")
    diagnostics = [
        f"Spearman correlation between the two primary indicators is {s['spearman_assault_hate']:.3f} "
        f"(n = 158). Of 40 neighbourhoods in each top-ranked set, {s['overlapping_top40']} overlap "
        f"({100*s['overlapping_top40']/40:.0f}% of either set). Higher recorded assault rates therefore "
        "tend to accompany higher recorded hate-crime rates, while substantial differences remain. "
        "This association does not establish why events occur or whether one indicator causes the other.",
        f"Using 2025 population as a size proxy, correlation with three-year hate-event counts is "
        f"{diagnostic.loc['population_vs_hate_count','spearman_rho']:.3f}; correlation with the mean annual "
        f"hate-event rate is {diagnostic.loc['population_vs_hate_rate','spearman_rho']:.3f}. "
        "This supports examining population-adjusted rates alongside counts, while neither establishes "
        "individual exposure or removes all differences in community context.",
        "Sensitivity checks compare the primary hate ranking with counts, reporting-year rates, and "
        "2025-only rates. Count-based ranks can include more than 40 neighbourhoods because ties are retained. "
        "The 2025-only ranking changes both the time window and the amount of event information, so its "
        "difference from the primary ranking is not a pure estimate of statistical uncertainty."]
    predictive = [
        "One ordinary least squares model predicts each neighbourhood's annual assault rate from its "
        "previous calendar year's rate [3]. Training targets span 2015-2024 (1,580 neighbourhood-year rows); "
        "2025 is held out (158 rows). All training target years precede the test year. The 2023-2025 summary "
        "rates, rankings, neighbourhood IDs and 2025 outcomes are excluded from the feature set.",
        f"The fitted equation is predicted rate = {coef['intercept']:.3f} + "
        f"{coef['slope']:.6f} × previous annual rate. No hyperparameters were tuned and no predictions "
        "were clipped. Historical rolling checks for 2022-2024 refit the same model using only preceding "
        "target years; these diagnostics are reported separately from the final 2025 test.",
        "MAE measures average absolute prediction error; RMSE places more weight on large errors. "
        "Both are in rate points per 100,000 residents, not event counts. R squared compares squared error "
        "against the observed test-year mean [4]. The persistence baseline simply uses each neighbourhood's "
        "previous annual rate."]
    model_interpretation = (
        f"OLS test MAE is {ols['mae']:.2f}, compared with {baseline['mae']:.2f} for the baseline; "
        f"RMSE is {ols['rmse']:.2f} versus {baseline['rmse']:.2f}. OLS is worse on both measures. "
        f"Its R squared of {ols['r2']:.3f} reflects substantial between-neighbourhood persistence and "
        "does not demonstrate improvement over the stronger baseline. Rolling checks are mixed: OLS "
        "has lower MAE in 2022-2024, but lower RMSE only in 2022. There is no consistent evidence of "
        "additional forecasting value from fitting this simple regression.")
    interpretation = [
        "The two community indicators should remain separate when joined to school records. Their "
        "partial overlap suggests that relying on either alone would omit some neighbourhoods highlighted "
        "by the other. Counts indicate observed event volume; rates provide a resident-adjusted comparison. "
        "Neither should be treated as a direct measure of student need or as a school performance score.",
        "For the next group stage, join on neighbourhood_id and interpret these community indicators "
        "alongside the school data and community knowledge. A high observed rate can prompt further discussion "
        "about program relevance, but this analysis does not establish that any school needs, would "
        "benefit from, or should receive a particular intervention. The model is a transparent analytical "
        "exercise and should not determine outreach priorities."]
    limitations = [
        "Police-recorded events depend on reporting, verification and geographic assignment. Zero observed "
        "hate events do not imply no hate or discrimination. Eight recent events have no assignable community.",
        "Assault is a proxy for violence. Offence, event and victim units can differ across crime categories, "
        "and hate and assault measures may overlap; they must not be added as independent events.",
        "Resident populations do not measure visitors, commuters or school catchments. Earlier denominators "
        "were reconstructed from the same published file, not from an independent population source.",
        "Hate counts are sparse and rank positions can change with the chosen period. Occurrence-year "
        "records are conditional on the supplied reporting/verification cutoff; a lower recent count "
        "cannot by itself establish a real decline.",
        "Repeated observations concern the same neighbourhoods, with possible temporal and spatial "
        "dependence. The test assesses a later year in known communities, not unseen communities. "
        "No independent-sample significance tests or prediction intervals are claimed.",
        "All years come from one retrospectively revised snapshot. This holdout avoids direct target-year "
        "feature leakage but is not a real-time backtest using data frozen at each prediction date. "
        "The one-feature model omits changes in social conditions and cannot establish causality."]
    sources = [
        ("1", "Toronto Police Service. Neighbourhood Crime Rates Open Data. Supplied CSV snapshot.",
         "https://data.tps.ca/datasets/TorontoPS::neighbourhood-crime-rates-open-data/explore"),
        ("2", "Toronto Police Service. Hate Crimes Open Data. Supplied CSV snapshot.",
         "https://data.tps.ca/datasets/TorontoPS::hate-crimes-open-data/about"),
        ("3", "scikit-learn. LinearRegression documentation. Accessed November 30 2026.",
         "https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LinearRegression.html"),
        ("4", "scikit-learn. Model evaluation and regression metrics. Accessed November 30 2026.",
         "https://scikit-learn.org/stable/modules/model_evaluation.html#regression-metrics")]

    desc_rows = []
    for field, label in [("violence_raw", "Assault based rate"), ("hate_crime_raw", "Hate crime rate")]:
        row = descriptive.loc[field]
        desc_rows.append([label, f"{row['mean']:.2f}", f"{row['50%']:.2f}",
                          f"{row['25%']:.2f} to {row['75%']:.2f}", f"{row['max']:.2f}"])
    sens_rows = []
    for field, label in [("rank_hate_crime_count", "Three year event count"),
                         ("rank_hate_crime_reported_year", "Reporting year rate"),
                         ("rank_hate_crime_2025", "2025 only rate")]:
        row = sensitivity.loc[field]
        sens_rows.append([label, str(int(row.alternative_top_set_size)), str(int(row.overlap)),
                          f"{row.mean_absolute_rank_change:.2f}"])
    metric_rows = [[label, f"{m['mae']:.2f}", f"{m['rmse']:.2f}", f"{m['r2']:.3f}"]
                   for label, m in [("Lagged linear regression", ols), ("Previous year baseline", baseline)]]

    def md_table(headers, rows):
        return "\n".join(["| " + " | ".join(headers) + " |",
                          "| " + " | ".join(["---"]*len(headers)) + " |"] +
                         ["| " + " | ".join(row) + " |" for row in rows])

    md = ["# Neighbourhood crime analysis", "Xiaowu Wu | Member A | Schools and Their Communities", opening,
          "## Data Preparation", *preparation, "## Descriptive Analysis",
          md_table(["Indicator", "Mean", "Median", "Interquartile range", "Maximum"], desc_rows), description,
          "![Top ten rates](analysis_output/figures/01_top10_rates.png)",
          "![Distributions](analysis_output/figures/02_distributions.png)",
          "## Diagnostic Analysis", *diagnostics,
          md_table(["Alternative hate ranking", "Top set size", "Overlap with primary 40", "Mean absolute rank change"], sens_rows),
          "## Visualization", "Four figures are supplied as PNG and SVG: top-ten rates, rate distributions, "
          "the assault/hate association, and held-out predictions with residuals. Rates are shown in their "
          "original units; figures display observed indicators without implying school-level outcomes.",
          "![Assault and hate rate association](analysis_output/figures/03_assault_and_hate_rates.png)",
          "## Predictive Analysis", *predictive,
          md_table(["2025 test method", "MAE", "RMSE", "R squared"], metric_rows), model_interpretation,
          "![Prediction diagnostics](analysis_output/figures/04_prediction_diagnostics.png)",
          "## Interpretation", *interpretation, "## Limitations", *["- "+x for x in limitations],
          "## Reproducibility", "Run `python clean_and_rank.py`, then `python analyze_A.py`. "
          "The cleaned handoff remains in `output/neighbourhood_rankings.csv`. Analysis tables, per-community "
          "predictions, coefficients and metrics are in `analysis_output/`. See README.md for the full workflow.",
          "## Sources", *[f"[{n}] {label} [Source]({url})" for n,label,url in sources]]
    (BASE / "report_section_A.md").write_text("\n\n".join(md), encoding="utf-8")

    doc = Document()
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(.65)
    section.left_margin = section.right_margin = Inches(.7)
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(10)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.06
    for name in ["Title", "Subtitle", "Heading 1", "Heading 2"]:
        doc.styles[name].font.color.rgb = RGBColor(0, 0, 0)
        doc.styles[name].font.name = "Calibri"
    doc.styles["Title"].font.size = Pt(23)
    # The default template has a paragraph border under its Title style.
    for style in doc.styles:
        for border in list(style.element.iter(qn("w:pBdr"))):
            border.getparent().remove(border)
    doc.styles["Heading 1"].font.size = Pt(14)
    doc.styles["Heading 1"].paragraph_format.space_before = Pt(9)
    doc.core_properties.author = "Xiaowu Wu"
    doc.core_properties.title = "Neighbourhood crime analysis"

    def paragraph(text):
        doc.add_paragraph(text)

    def heading(text):
        doc.add_heading(text, 1)

    def table(headers, rows, widths):
        t = doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for column, width in zip(t.columns, widths):
            column.width = Inches(width)
        for cell, text, width in zip(t.rows[0].cells, headers, widths):
            cell.text = text
            cell.width = Inches(width)
        for row in rows:
            for cell, text, width in zip(t.add_row().cells, row, widths):
                cell.text = text
                cell.width = Inches(width)
        for i, row in enumerate(t.rows):
            for j, cell in enumerate(row.cells):
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                props = cell._tc.get_or_add_tcPr()
                borders = OxmlElement("w:tcBorders")
                for edge in ["top", "left", "bottom", "right"]:
                    el = OxmlElement("w:"+edge)
                    el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:color"), "D9D9D9")
                    borders.append(el)
                props.append(borders)
                margins = OxmlElement("w:tcMar")
                for edge in ["top", "left", "bottom", "right"]:
                    el = OxmlElement("w:"+edge); el.set(qn("w:w"), "75"); el.set(qn("w:type"), "dxa"); margins.append(el)
                props.append(margins)
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "E8EEF2" if i == 0 else "FFFFFF")
                props.append(shade)
                for p in cell.paragraphs:
                    p.paragraph_format.space_after = Pt(2)
                    p.paragraph_format.space_before = Pt(2)
                    if j > 0: p.alignment = 1
                    for run in p.runs:
                        run.font.size = Pt(9)
                        run.bold = i == 0
        repeat = OxmlElement("w:tblHeader"); t.rows[0]._tr.get_or_add_trPr().append(repeat)
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    def figure(filename, caption, width=6.1):
        p = doc.add_paragraph()
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(OUT / "figures" / filename), width=Inches(width))
        p = doc.add_paragraph(caption)
        p.paragraph_format.space_after = Pt(6)
        for run in p.runs: run.font.size = Pt(9)

    def hyperlink(paragraph, text, url):
        relationship = paragraph.part.relate_to(url,
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
        link = OxmlElement("w:hyperlink"); link.set(qn("r:id"), relationship)
        run = OxmlElement("w:r"); props = OxmlElement("w:rPr")
        color = OxmlElement("w:color"); color.set(qn("w:val"), "286487"); props.append(color)
        run.append(props); node = OxmlElement("w:t"); node.text = text; run.append(node)
        link.append(run); paragraph._p.append(link)

    doc.add_paragraph("Neighbourhood crime analysis", "Title")
    doc.add_paragraph("Xiaowu Wu  |  Member A  |  Schools and Their Communities", "Subtitle")
    paragraph(opening)
    heading("Data Preparation")
    for text in preparation: paragraph(text)
    heading("Descriptive Analysis")
    table(["Indicator", "Mean", "Median", "Middle 50 percent", "Maximum"], desc_rows, [2.0, .85, .85, 1.55, .9])
    paragraph(description)

    doc.add_page_break()
    heading("Diagnostic Analysis and Visualization")
    for text in diagnostics[:2]: paragraph(text)
    figure("03_assault_and_hate_rates.png", "Figure 1  Each point is a neighbourhood. Both indicators are mean annual rates for 2023 to 2025.", width=5.65)
    paragraph(diagnostics[2])
    table(["Alternative hate ranking", "Top set size", "Overlap", "Mean absolute rank change"], sens_rows, [2.7, 1.0, 1.0, 1.3])
    paragraph("The overlap column compares each alternative set with the primary 40 neighbourhoods. "
              "Top-ten bar charts and distribution plots are also supplied as separate PNG and SVG files.")

    doc.add_page_break()
    heading("Predictive Analysis")
    for text in predictive: paragraph(text)
    table(["2025 test method", "MAE", "RMSE", "R squared"], metric_rows, [3.5, .85, .85, .85])
    figure("04_prediction_diagnostics.png", "Figure 2  Predictions and residuals for 158 held-out 2025 observations. All values are rate points per 100,000 residents.", width=6.35)
    paragraph(model_interpretation)

    doc.add_page_break()
    heading("Interpretation")
    for text in interpretation: paragraph(text)
    heading("Limitations")
    for text in limitations:
        doc.add_paragraph(text, "List Bullet")
    heading("Sources")
    for n, label, url in sources:
        p = doc.add_paragraph(f"[{n}] {label} ")
        hyperlink(p, "Source link", url)
        for run in p.runs: run.font.size = Pt(9)
    doc.save(BASE / "Xiaowu_Wu_Neighbourhood_Crime_Report.docx")

    # An ordinary notebook front end reuses the readable scripts.
    def cell(kind, text):
        c = {"cell_type": kind, "metadata": {}, "source": text.splitlines(keepends=True)}
        if kind == "code": c.update(execution_count=None, outputs=[])
        return c
    notebook = {"nbformat": 4, "nbformat_minor": 5,
                "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                             "language_info": {"name": "python", "version": "3.12"}},
                "cells": [cell("markdown", "# Member A neighbourhood analysis\n\nOpen this notebook from the extracted FinalProject_A folder. Run the cells in order. The scripts and both original CSV files must remain beside this notebook. Install requirements.txt in your environment first.\n"),
                    cell("code", "from pathlib import Path\nimport runpy\nimport pandas as pd\nfrom IPython.display import display, Image, Markdown\nbase = Path.cwd()\nassert (base / 'analyze_A.py').exists(), 'Open the notebook from FinalProject_A'\n"),
                    cell("markdown", "## Data Preparation\nRebuild the cleaned tables from the supplied snapshots. Original CSVs remain unchanged.\n"),
                    cell("code", "runpy.run_path(str(base / 'clean_and_rank.py'), run_name='__main__')\n"),
                    cell("markdown", "## Descriptive Diagnostic and Predictive Analysis\nOne lagged OLS specification is evaluated against persistence. Training targets end in 2024; 2025 is the final holdout. Historical checks use earlier years only.\n"),
                    cell("code", "runpy.run_path(str(base / 'analyze_A.py'), run_name='__main__')\nfor name in ['descriptive_statistics.csv', 'diagnostic_correlations.csv', 'ranking_sensitivity.csv', 'model_metrics.csv']:\n    print(name)\n    display(pd.read_csv(base / 'analysis_output' / name))\n"),
                    cell("markdown", "## Visualization\nFour figures in original rate units.\n"),
                    cell("code", "for path in sorted((base / 'analysis_output' / 'figures').glob('*.png')):\n    display(Image(filename=str(path)))\n"),
                    cell("markdown", "## Interpretation and Limitations\nThe report explains the associations, the stronger 2025 baseline, and reporting, denominator and temporal limitations. README.md maps all eight checklist items to their evidence.\n"),
                    cell("code", "display(Markdown((base / 'report_section_A.md').read_text()))\n")]}
    for i, c in enumerate(notebook["cells"]): c["id"] = f"member-a-{i:02d}"
    (BASE / "analysis_A.ipynb").write_text(json.dumps(notebook, indent=2))

    notes = """# Member A notes and checklist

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
"""
    (BASE / "notes_A.md").write_text(notes)
    original_readme = BASE / "cleaning_README.md"
    if not original_readme.exists():
        original_readme.write_bytes((BASE / "README.md").read_bytes())
    readme = """# Member A neighbourhood crime analysis

This package covers data preparation, descriptive and diagnostic analysis, one predictive model,
visualization, interpretation, limitations and reproducible documentation for the group checklist.

## Main results

""" + opening + """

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
"""
    (BASE / "README.md").write_text(readme)
    (BASE / "requirements.txt").write_text(
        "numpy==2.3.5\npandas==2.2.3\nscipy==1.17.0\nscikit-learn==1.8.0\nmatplotlib==3.10.8\npython-docx==1.2.0\n")
    print("Created report, notebook, README and notes")


if __name__ == "__main__":
    main()
