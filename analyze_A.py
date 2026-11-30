"""Member A analysis. Run after clean_and_rank.py; never changes handoff CSVs.

Descriptive statistics, diagnostic comparisons, and one lagged OLS model.
The 2025 test year is held out; historical rolling checks use the same model.
"""

from pathlib import Path
import hashlib
import json
import platform

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

BASE = Path(__file__).resolve().parent
OUT = BASE / "analysis_output"
FIG = OUT / "figures"
BLUE = "#286487"
ORANGE = "#B86631"


def save_table(frame, filename):
    frame.to_csv(OUT / filename, index=False, encoding="utf-8-sig")


def save_figure(fig, filename):
    fig.savefig(FIG / f"{filename}.png", dpi=180, bbox_inches="tight")
    fig.savefig(FIG / f"{filename}.svg", bbox_inches="tight")
    plt.close(fig)


def score(actual, predicted):
    return {"mae": float(mean_absolute_error(actual, predicted)),
            "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
            "r2": float(r2_score(actual, predicted))}


def main():
    OUT.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    interface_path = BASE / "output/neighbourhood_rankings.csv"
    interface_hash = hashlib.sha256(interface_path.read_bytes()).hexdigest()
    ranks = pd.read_csv(interface_path)
    annual = pd.read_csv(BASE / "output/neighbourhood_crime_annual_cleaned.csv")
    hate_events = pd.read_csv(BASE / "output/hate_crime_events_cleaned.csv")
    audit = json.loads((BASE / "output/cleaning_audit.json").read_text())
    required = {"neighbourhood_id", "rank_violence", "rank_hate_crime",
                "violence_raw", "hate_crime_raw"}
    assert required <= set(ranks.columns)
    assert len(ranks) == ranks.neighbourhood_id.nunique() == 158
    assert not ranks[list(required)].isna().any().any()
    for value, rank in [("violence_raw", "rank_violence"),
                        ("hate_crime_raw", "rank_hate_crime")]:
        assert np.array_equal(ranks[value].rank(method="min", ascending=False), ranks[rank])

    # Descriptive: every community receives equal weight in this summary.
    fields = ["violence_raw", "hate_crime_raw", "hate_crime_count_2023_2025"]
    descriptive = ranks[fields].describe().T.reset_index(names="indicator")
    save_table(descriptive, "descriptive_statistics.csv")
    top_tables = []
    for rank, value in [("rank_violence", "violence_raw"),
                        ("rank_hate_crime", "hate_crime_raw")]:
        top = ranks.sort_values([rank, "neighbourhood_id"]).head(10)
        top_tables.append(top[["neighbourhood_id", "neighbourhood_name", rank, value]].copy())
    save_table(top_tables[0], "top10_violence.csv")
    save_table(top_tables[1], "top10_hate_crime.csv")

    # Diagnostic: descriptive associations, not causal explanations or tests.
    comparisons = [
        ("assault_rate_vs_hate_rate", "violence_raw", "hate_crime_raw"),
        ("population_vs_hate_count", "population_2025", "hate_crime_count_2023_2025"),
        ("population_vs_hate_rate", "population_2025", "hate_crime_raw"),
        ("hate_rate_vs_count_rank", "rank_hate_crime", "rank_hate_crime_count"),
        ("hate_occurrence_vs_reported_rank", "rank_hate_crime", "rank_hate_crime_reported_year")]
    diagnostics = pd.DataFrame([
        {"comparison": name, "x": x, "y": y, "n": len(ranks),
         "spearman_rho": ranks[x].corr(ranks[y], method="spearman")}
        for name, x, y in comparisons])
    save_table(diagnostics, "diagnostic_correlations.csv")
    top_v = set(ranks.loc[ranks.rank_violence <= 40, "neighbourhood_id"])
    top_h = set(ranks.loc[ranks.rank_hate_crime <= 40, "neighbourhood_id"])
    sensitivity = []
    for alt in ["rank_hate_crime_count", "rank_hate_crime_reported_year",
                "rank_hate_crime_2025"]:
        other = set(ranks.loc[ranks[alt] <= 40, "neighbourhood_id"])
        sensitivity.append({"alternative_rank": alt, "primary_top_set_size": len(top_h),
                            "alternative_top_set_size": len(other),
                            "overlap": len(top_h & other),
                            "mean_absolute_rank_change": (ranks.rank_hate_crime-ranks[alt]).abs().mean()})
    sensitivity = pd.DataFrame(sensitivity)
    save_table(sensitivity, "ranking_sensitivity.csv")
    overlap = ranks.loc[ranks.neighbourhood_id.isin(top_v & top_h),
                        ["neighbourhood_id", "neighbourhood_name", "rank_violence", "rank_hate_crime"]]
    save_table(overlap, "overlapping_top40_neighbourhoods.csv")

    # One feature only: the previous calendar year's observed assault rate.
    model_data = annual[["neighbourhood_id", "neighbourhood_name", "year",
                         "assault_rate_per_100k"]].sort_values(["neighbourhood_id", "year"]).copy()
    assert not model_data.duplicated(["neighbourhood_id", "year"]).any()
    grouped = model_data.groupby("neighbourhood_id", sort=False)
    model_data["previous_year"] = grouped.year.shift(1)
    model_data["previous_assault_rate_per_100k"] = grouped.assault_rate_per_100k.shift(1)
    model_data = model_data.dropna().copy()
    assert (model_data.year-model_data.previous_year).eq(1).all()
    model_data["split_2025"] = np.where(model_data.year == 2025, "test", "train")
    save_table(model_data, "model_input.csv")
    feature = ["previous_assault_rate_per_100k"]
    evaluations = []
    for test_year in [2022, 2023, 2024, 2025]:
        train = model_data[model_data.year < test_year]
        test = model_data[model_data.year == test_year].copy()
        assert train.year.max() < test.year.min()
        assert len(test) == test.neighbourhood_id.nunique() == 158
        model = LinearRegression().fit(train[feature], train.assault_rate_per_100k)
        pred = model.predict(test[feature])
        assert np.isfinite(pred).all() and (pred >= 0).all()
        for name, predictions in [("lagged_ols", pred),
                                  ("previous_year_baseline", test[feature[0]].to_numpy())]:
            evaluations.append({"test_year": test_year,
                                "evaluation": "final_holdout" if test_year == 2025 else "historical_rolling_check",
                                "model": name, "n_train": len(train), "n_test": len(test),
                                "train_target_start": int(train.year.min()),
                                "train_target_end": int(train.year.max()),
                                **score(test.assault_rate_per_100k, predictions)})
        if test_year == 2025:
            test["predicted_assault_rate_per_100k"] = pred
            test["baseline_assault_rate_per_100k"] = test[feature[0]]
            test["residual_actual_minus_predicted"] = test.assault_rate_per_100k - pred
            test["absolute_error"] = test.residual_actual_minus_predicted.abs()
            save_table(test, "predictions_2025.csv")
            final_model = {"target": "assault_rate_per_100k", "feature": feature[0],
                           "intercept": float(model.intercept_), "slope": float(model.coef_[0]),
                           "train_target_years": [2015, 2024], "test_target_year": 2025,
                           "n_train": len(train), "n_test": len(test),
                           "prediction_clipping": False, "hyperparameter_tuning": False}
    metrics = pd.DataFrame(evaluations)
    save_table(metrics, "model_metrics.csv")
    (OUT / "model_parameters.json").write_text(json.dumps(final_model, indent=2))

    # Visualization: stand-alone PNG and editable vector SVG versions.
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "figure.facecolor": "white"})
    fig, axs = plt.subplots(1, 2, figsize=(13, 5.8), layout="constrained")
    for ax, top, color, title, value in zip(axs, top_tables, [BLUE, ORANGE],
            ["Assault based violence indicator", "Hate crime indicator"], ["violence_raw", "hate_crime_raw"]):
        ax.barh(top.neighbourhood_name.iloc[::-1], top[value].iloc[::-1], color=color)
        ax.set_title(title, loc="left", fontsize=12)
        ax.set_xlabel("Mean annual rate per 100,000 residents")
        ax.grid(axis="x", alpha=.18)
        ax.set_axisbelow(True)
    fig.suptitle("Ten highest observed neighbourhood rates in 2023 to 2025", fontsize=15, fontweight="bold")
    save_figure(fig, "01_top10_rates")
    fig, axs = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for ax, field, color, title in zip(axs, ["violence_raw", "hate_crime_raw"], [BLUE, ORANGE],
                                      ["Assault based indicator", "Hate crime indicator"]):
        ax.hist(ranks[field], bins=22, color=color, edgecolor="white")
        ax.axvline(ranks[field].median(), color="#222222", ls="--", label=f"Median {ranks[field].median():.2f}")
        ax.set(title=title, xlabel="Mean annual rate per 100,000", ylabel="Neighbourhoods")
        ax.legend(frameon=False)
    save_figure(fig, "02_distributions")
    rho = float(diagnostics.loc[0, "spearman_rho"])
    fig, ax = plt.subplots(figsize=(8, 5.2), layout="constrained")
    ax.scatter(ranks.violence_raw, ranks.hate_crime_raw, color=BLUE, alpha=.7, s=30)
    ax.set(xlabel="Mean annual assault rate per 100,000", ylabel="Mean annual hate crime rate per 100,000",
           title=f"Different indicators of community context   Spearman rho = {rho:.3f}")
    for hood in [79, 170]:
        point = ranks.loc[ranks.neighbourhood_id == hood].iloc[0]
        ax.annotate(point.neighbourhood_name, (point.violence_raw, point.hate_crime_raw),
                    xytext=(5, 8), textcoords="offset points", fontsize=9)
    ax.grid(alpha=.15)
    save_figure(fig, "03_assault_and_hate_rates")
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
    axs[0].scatter(test.assault_rate_per_100k, test.predicted_assault_rate_per_100k, color=BLUE, alpha=.7)
    bound = max(test.assault_rate_per_100k.max(), test.predicted_assault_rate_per_100k.max())*1.05
    axs[0].plot([0, bound], [0, bound], "--", color="#444444", label="Perfect prediction")
    axs[0].set(xlabel="Observed 2025 rate", ylabel="Predicted 2025 rate", title="Held out 2025 predictions")
    axs[0].legend(frameon=False)
    axs[1].scatter(test.predicted_assault_rate_per_100k, test.residual_actual_minus_predicted,
                   color=ORANGE, alpha=.7)
    axs[1].axhline(0, ls="--", color="#444444")
    axs[1].set(xlabel="Predicted 2025 rate", ylabel="Observed minus predicted", title="Prediction errors")
    for ax in axs: ax.grid(alpha=.15)
    save_figure(fig, "04_prediction_diagnostics")

    holdout = metrics[metrics.test_year == 2025].set_index("model")
    summary = {"n_neighbourhoods": len(ranks), "analysis_years": [2023, 2024, 2025],
               "spearman_assault_hate": rho, "top40_violence_size": len(top_v),
               "top40_hate_size": len(top_h), "overlapping_top40": len(top_v & top_h),
               "zero_hate_neighbourhoods": int(ranks.hate_crime_raw.eq(0).sum()),
               "assignable_hate_events_2023_2025": int(ranks.hate_crime_count_2023_2025.sum()),
               "unassignable_hate_events_2023_2025": audit["unassignable_hate_records_in_analysis_period"],
               "holdout": holdout[["mae", "rmse", "r2"]].to_dict(orient="index"),
               "model": final_model, "handoff_csv_sha256": interface_hash,
               "software": {"python": platform.python_version(), "pandas": pd.__version__,
                            "numpy": np.__version__, "scipy": scipy.__version__,
                            "scikit-learn": sklearn.__version__, "matplotlib": matplotlib.__version__}}
    (OUT / "analysis_summary.json").write_text(json.dumps(summary, indent=2))
    assert hashlib.sha256(interface_path.read_bytes()).hexdigest() == interface_hash
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    main()
