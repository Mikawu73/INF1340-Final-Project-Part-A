"""Clean the supplied TPS CSV snapshots and rank Toronto neighbourhoods.

Python 3.10+ standard library only. Run: python clean_and_rank.py
Original files remain unchanged; all generated tables go to output/.
"""

from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import csv
import hashlib
import json
import math
import re
import statistics

BASE = Path(__file__).resolve().parent
OUT = BASE / "output"
YEARS = (2023, 2024, 2025)
CATEGORIES = ("ASSAULT", "AUTOTHEFT", "BIKETHEFT", "BREAKENTER", "HOMICIDE",
              "ROBBERY", "SHOOTING", "THEFTFROMMV", "THEFTOVER")
BIAS_FIELDS = ("AGE_BIAS", "MENTAL_OR_PHYSICAL_DISABILITY", "RACE_BIAS",
               "ETHNICITY_BIAS", "LANGUAGE_BIAS", "RELIGION_BIAS",
               "SEXUAL_ORIENTATION_BIAS", "GENDER_BIAS")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(name, rows, fields=None):
    rows = list(rows)
    fields = fields or list(rows[0])
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def numeric(value):
    if value is None or not str(value).strip():
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"Invalid nonnegative numeric value: {value!r}")
    return int(number) if number.is_integer() else number


def iso_date(value):
    return datetime.strptime(value, "%m/%d/%Y %I:%M:%S %p").date().isoformat()


def add_rank(rows, value_field, rank_field):
    """Descending competition ranks: equal values share ranks (1, 2, 2, 4)."""
    values = sorted((r[value_field] for r in rows if r[value_field] is not None), reverse=True)
    positions = {}
    for position, value in enumerate(values, 1):
        positions.setdefault(value, position)
    for row in rows:
        row[rank_field] = positions.get(row[value_field])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    OUT.mkdir(exist_ok=True)
    crime_paths = list(BASE.glob("Neighbourhood_Crime_Rates*.csv"))
    hate_paths = list(BASE.glob("HATE_CRIME_OPEN_DATA*.csv"))
    require(len(crime_paths) == len(hate_paths) == 1, "Expected exactly one input CSV of each type")
    crime_path, hate_path = crime_paths[0], hate_paths[0]
    crime_source, hate_source = read_csv(crime_path), read_csv(hate_path)
    audit = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "analysis_years": YEARS,
        "sources": [{"file": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                     "bytes": p.stat().st_size} for p in (crime_path, hate_path)],
        "input_crime_rows": len(crime_source), "input_hate_rows": len(hate_source),
        "original_missing_cells": {"crime": sum(v.strip() == "" for r in crime_source for v in r.values()),
                                   "hate": dict(Counter(k for r in hate_source for k, v in r.items() if v.strip() == ""))},
    }
    cleaned_crime, neighbourhoods = [], {}
    whitespace_changes = 0
    for source in crime_source:
        row = {k.lower(): (v.strip() if k == "NEIGHBOURHOOD_NAME" else numeric(v))
               for k, v in source.items()}
        hood = numeric(source["HOOD_158"])
        require(isinstance(hood, int), "Noninteger crime neighbourhood ID")
        require(hood not in neighbourhoods, f"Duplicate neighbourhood {hood}")
        name = source["NEIGHBOURHOOD_NAME"].strip()
        require(bool(name), "Missing neighbourhood name")
        row["neighbourhood_id"] = hood
        row["neighbourhood_name"] = name
        cleaned_crime.append(row)
        neighbourhoods[hood] = name
    require(len(neighbourhoods) == 158, "Expected 158 unique neighbourhoods")

    # Recover each year's denominator from TPS's published count/rate pairs.
    # Use the median across available categories, then round to integer residents.
    annual, populations = [], {}
    max_spread = max_round_error = max_population_2025_difference = 0
    annual_years = sorted(int(m[1]) for key in crime_source[0]
                          if (m := re.fullmatch(r"ASSAULT_(\d{4})", key)))
    for source in crime_source:
        hood = int(source["HOOD_158"])
        for year in annual_years:
            estimates = []
            record = {"neighbourhood_id": hood, "neighbourhood_name": neighbourhoods[hood], "year": year}
            for category in CATEGORIES:
                count, rate = numeric(source[f"{category}_{year}"]), numeric(source[f"{category}_RATE_{year}"])
                require(count is not None and rate is not None, f"Missing count/rate: {hood}/{year}/{category}")
                require(isinstance(count, int), "Crime counts must be integers")
                require((count == 0) == (rate == 0), "Inconsistent zero count/rate")
                record[f"{category.lower()}_count"] = count
                record[f"{category.lower()}_rate_per_100k"] = rate
                if count > 0:
                    estimates.append(count * 100000 / rate)
            require(bool(estimates), "Cannot recover population denominator")
            median = statistics.median(estimates)
            population = round(median)
            spread = max(estimates) - min(estimates)
            require(spread < 0.05 and abs(median - population) < 0.05, "Population recovery inconsistent")
            max_spread, max_round_error = max(max_spread, spread), max(max_round_error, abs(median - population))
            if year == 2025:
                difference = abs(population - int(source["POPULATION_2025"]))
                max_population_2025_difference = max(max_population_2025_difference, difference)
                require(difference == 0, "Recovered population differs from supplied 2025 population")
            populations[(hood, year)] = population
            record["population_derived_from_published_rates"] = population
            annual.append(record)
    annual.sort(key=lambda r: (r["neighbourhood_id"], r["year"]))
    annual_lookup = {(r["neighbourhood_id"], r["year"]): r for r in annual}

    cleaned_hate, excluded_hate, seen = [], [], {}
    duplicates_removed = 0
    bias_label_changes = 0
    for source in hate_source:
        stripped = {k: v.strip() for k, v in source.items()}
        whitespace_changes += sum(source[k] != stripped[k] for k in source)
        event = stripped["EVENT_UNIQUE_ID"]
        require(bool(event), "Missing hate-crime event identifier")
        if event in seen:
            require({k: v for k, v in stripped.items() if k != "OBJECTID"} == seen[event],
                    f"Conflicting records for event {event}; manual review required")
            duplicates_removed += 1
            continue
        seen[event] = {k: v for k, v in stripped.items() if k != "OBJECTID"}
        row = {k.lower(): v for k, v in stripped.items()}
        for column in ("OCCURRENCE_DATE", "REPORTED_DATE"):
            row[column.lower()] = iso_date(stripped[column])
        for column in ("OCCURRENCE_YEAR", "REPORTED_YEAR"):
            year = numeric(stripped[column])
            require(isinstance(year, int), "Missing or invalid year")
            require(str(year) == row[column.lower().replace("year", "date")][:4], "Date/year mismatch")
            row[column.lower()] = year
        for column in ("MULTIPLE_BIAS", "ARREST_MADE"):
            value = stripped[column].casefold()
            require(value in ("yes", "no"), f"Unexpected boolean {column}")
            row[column.lower()] = value == "yes"
        for column in BIAS_FIELDS:
            value = stripped[column]
            if column == "SEXUAL_ORIENTATION_BIAS":
                fixed = re.sub(r"2slgbtq\+", "2SLGBTQ+", value, flags=re.I)
                bias_label_changes += fixed != value
                value = fixed
            row[column.lower()] = value  # Blank bias labels remain unspecified, never imputed.
        raw_id = stripped["HOOD_158"]
        hood = int(raw_id) if raw_id.isdigit() else None
        valid = hood in neighbourhoods
        row["neighbourhood_id"] = hood if valid else None
        row["neighbourhood_name"] = neighbourhoods.get(hood, "")
        row["included_in_neighbourhood_analysis"] = valid
        row["exclusion_reason"] = "" if valid else f"Unassignable neighbourhood code: {raw_id}"
        if valid:
            supplied_name = re.sub(r"\s*\(\d+\)$", "", stripped["NEIGHBOURHOOD_158"]).strip()
            require(supplied_name == neighbourhoods[hood], "Neighbourhood name/ID conflict")
        else:
            excluded_hate.append(row)
        cleaned_hate.append(row)

    hate_counts = Counter((r["neighbourhood_id"], r["occurrence_year"]) for r in cleaned_hate
                          if r["included_in_neighbourhood_analysis"])
    reported_counts = Counter((r["neighbourhood_id"], r["reported_year"]) for r in cleaned_hate
                              if r["included_in_neighbourhood_analysis"])
    hate_annual = []
    for hood in sorted(neighbourhoods):
        for year in range(2018, 2026):
            count = hate_counts[(hood, year)]
            hate_annual.append({"neighbourhood_id": hood, "neighbourhood_name": neighbourhoods[hood],
                               "year": year, "hate_crime_count_occurrence_year": count,
                               "hate_crime_count_reported_year": reported_counts[(hood, year)],
                               "population_derived_from_published_rates": populations[(hood, year)],
                               "hate_crime_rate_per_100k": count * 100000 / populations[(hood, year)]})

    rankings = []
    for hood, name in sorted(neighbourhoods.items()):
        recent = [annual_lookup[(hood, year)] for year in YEARS]
        rate = statistics.mean(hate_counts[(hood, y)] * 100000 / populations[(hood, y)] for y in YEARS)
        row = {"neighbourhood_id": hood, "neighbourhood_name": name,
               "rank_violence": None, "rank_hate_crime": None,
               "violence_raw": statistics.mean(r["assault_rate_per_100k"] for r in recent),
               "hate_crime_raw": rate,
               "analysis_start_year": YEARS[0], "analysis_end_year": YEARS[-1],
               "violence_indicator": "mean_annual_assault_rate_per_100k",
               "hate_crime_indicator": "mean_annual_unique_event_rate_per_100k_occurrence_year",
               "assault_count_2023_2025": sum(r["assault_count"] for r in recent),
               "robbery_mean_annual_rate_per_100k": statistics.mean(r["robbery_rate_per_100k"] for r in recent),
               "shooting_mean_annual_rate_per_100k": statistics.mean(r["shooting_rate_per_100k"] for r in recent),
               "hate_crime_count_2023_2025": sum(hate_counts[(hood, y)] for y in YEARS),
               "hate_crime_mean_annual_reported_rate_per_100k": statistics.mean(reported_counts[(hood, y)] * 100000 / populations[(hood, y)] for y in YEARS),
               "population_2025": populations[(hood, 2025)],
               "assault_rate_2025_per_100k": recent[-1]["assault_rate_per_100k"],
               "hate_crime_count_2025": hate_counts[(hood, 2025)],
               "hate_crime_rate_2025_per_100k": hate_counts[(hood, 2025)] * 100000 / populations[(hood, 2025)]}
        rankings.append(row)
    for value, rank in [("violence_raw", "rank_violence"), ("hate_crime_raw", "rank_hate_crime"),
                        ("robbery_mean_annual_rate_per_100k", "rank_robbery"),
                        ("shooting_mean_annual_rate_per_100k", "rank_shooting"),
                        ("hate_crime_count_2023_2025", "rank_hate_crime_count"),
                        ("hate_crime_mean_annual_reported_rate_per_100k", "rank_hate_crime_reported_year"),
                        ("assault_rate_2025_per_100k", "rank_violence_2025"),
                        ("hate_crime_rate_2025_per_100k", "rank_hate_crime_2025")]:
        add_rank(rankings, value, rank)
    for row in rankings:
        row["top_quartile_violence"] = row["rank_violence"] <= math.ceil(len(rankings) / 4)
        row["top_quartile_hate_crime"] = row["rank_hate_crime"] <= math.ceil(len(rankings) / 4)
    outlier_summary = {}
    for value, flag in (("violence_raw", "violence_upper_outlier_iqr"),
                        ("hate_crime_raw", "hate_crime_upper_outlier_iqr")):
        q1, _, q3 = statistics.quantiles([r[value] for r in rankings], n=4, method="inclusive")
        upper = q3 + 1.5 * (q3 - q1)
        for row in rankings:
            row[flag] = row[value] > upper
        outlier_summary[value] = {"upper_fence": upper, "flagged_ids": [r["neighbourhood_id"] for r in rankings if r[flag]],
                                  "decision": "Retain all: high observed values are central to the ranking question, not proven data errors"}
    rankings.sort(key=lambda r: (r["rank_violence"], r["neighbourhood_id"]))
    require(sum(r["hate_crime_count_2023_2025"] for r in rankings) ==
            sum(r["included_in_neighbourhood_analysis"] and r["occurrence_year"] in YEARS for r in cleaned_hate),
            "Hate-crime reconciliation failed")

    audit.update({"unique_neighbourhoods": len(rankings), "duplicate_hate_events_removed": duplicates_removed,
                  "cleaned_hate_records": len(cleaned_hate), "unassignable_hate_records": len(excluded_hate),
                  "unassignable_hate_records_in_analysis_period": sum(r["occurrence_year"] in YEARS for r in excluded_hate),
                  "geocoded_hate_events_in_analysis_period": sum(r["hate_crime_count_2023_2025"] for r in rankings),
                  "zero_hate_neighbourhoods_in_analysis_period": sum(r["hate_crime_count_2023_2025"] == 0 for r in rankings),
                  "whitespace_cells_trimmed_hate": whitespace_changes,
                  "sexual_orientation_label_cells_normalized": bias_label_changes,
                  "population_derivation_max_cross_category_spread_residents": max_spread,
                  "population_derivation_max_rounding_error_residents": max_round_error,
                  "population_2025_max_difference_from_supplied": max_population_2025_difference,
                  "occurrence_date_range": [min(r["occurrence_date"] for r in cleaned_hate), max(r["occurrence_date"] for r in cleaned_hate)],
                  "reported_date_range": [min(r["reported_date"] for r in cleaned_hate), max(r["reported_date"] for r in cleaned_hate)],
                  "rank_method": "descending competition (1,2,2,4), no rounding before ranking",
                  "upper_outliers_retained": outlier_summary,
                  "checks_passed": ["158 unique official IDs", "nonnegative numeric values", "date/year consistency",
                                    "event identifier uniqueness/conflict check", "neighbourhood name/ID match",
                                    "cross-category population denominator consistency", "2025 supplied population reconciliation",
                                    "recent hate counts reconcile to eligible unique events"]})
    write_csv("neighbourhood_crime_cleaned.csv", cleaned_crime)
    write_csv("neighbourhood_crime_annual_cleaned.csv", annual)
    write_csv("hate_crime_events_cleaned.csv", cleaned_hate)
    write_csv("hate_crime_events_excluded_from_rankings.csv", excluded_hate, list(cleaned_hate[0]))
    write_csv("hate_crime_neighbourhood_annual.csv", hate_annual)
    write_csv("neighbourhood_rankings.csv", rankings)
    write_csv("violence_rankings.csv", rankings)
    write_csv("hate_crime_rankings.csv", sorted(rankings, key=lambda r: (r["rank_hate_crime"], r["neighbourhood_id"])))
    (OUT / "cleaning_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(audit, indent=2))
    for label, key in (("VIOLENCE", "rank_violence"), ("HATE", "rank_hate_crime")):
        print(label, "TOP 10")
        for row in sorted(rankings, key=lambda r: (r[key], r["neighbourhood_id"]))[:10]:
            print(row[key], row["neighbourhood_id"], row["neighbourhood_name"],
                  round(row["violence_raw" if label == "VIOLENCE" else "hate_crime_raw"], 3))


if __name__ == "__main__":
    main()
