import json
import sys
from pathlib import Path

import pandas as pd

CLEAN_CSV = Path("data/clean/air_quality_clean.csv")
CITIES_PATH = Path("config/cities.json")

POLLUTANTS = ["pm10", "pm25", "co", "no2", "o3"]
EXPECTED_COLUMNS = ["time", *POLLUTANTS, "city", "source"]

# Rough sanity limits (ug/m3). Anything above is almost certainly an error.
# These are my starting guesses: look at your own data and adjust them.
MAX_PLAUSIBLE = {"pm10": 2000, "pm25": 1000, "co": 50000, "no2": 1000, "o3": 1000}
MAX_MISSING_SHARE = 0.20    # fail if more than 20% of a column is empty for a city
MAX_STALE_HOURS = 6         # fail if a city's newest reading is older than this


def check_columns(df):
    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    return [f"Missing columns: {missing}"] if missing else []


def check_duplicates(df):
    n = df.duplicated(subset=["city", "time"]).sum()
    return [f"{n} duplicate city/time rows"] if n else []


def check_cities(df):
    with open(CITIES_PATH) as f:
        expected = {c["name"] for c in json.load(f)}
    missing = expected - set(df["city"].unique())
    return [f"No data for cities: {sorted(missing)}"] if missing else []


def check_ranges(df):
    problems = []
    for col in POLLUTANTS:
        negatives = (df[col] < 0).sum()
        too_high = (df[col] > MAX_PLAUSIBLE[col]).sum()
        if negatives:
            problems.append(f"{col}: {negatives} negative values")
        if too_high:
            problems.append(f"{col}: {too_high} values above {MAX_PLAUSIBLE[col]}")
    return problems


def check_missing_share(df):
    problems = []
    share = df.groupby("city")[POLLUTANTS].agg(lambda s: s.isna().mean())
    for city, row in share.iterrows():
        for col, value in row.items():
            if value > MAX_MISSING_SHARE:
                problems.append(f"{city} {col}: {value:.0%} missing")
    return problems


def check_freshness(df):
    now = pd.Timestamp.now(tz="Africa/Lagos").tz_localize(None)
    problems = []
    for city, latest in df.groupby("city")["time"].max().items():
        age_hours = (now - latest).total_seconds() / 3600
        if age_hours > MAX_STALE_HOURS:
            problems.append(f"{city}: newest reading is {age_hours:.1f} hours old")
    return problems


def find_gaps(df):
    warnings = []
    for city, group in df.groupby("city"):
        expected = pd.date_range(group["time"].min(), group["time"].max(), freq="h")
        missing = len(expected) - group["time"].nunique()
        if missing:
            warnings.append(f"{city}: {missing} hourly rows missing between first and last reading")
    return warnings


def main():
    if not CLEAN_CSV.exists():
        print(f"ERROR: {CLEAN_CSV} not found")
        sys.exit(1)

    df = pd.read_csv(CLEAN_CSV)
    if df.empty:
        print("ERROR: clean file has no rows")
        sys.exit(1)

    errors = check_columns(df)
    if errors:
        for e in errors:
            print("ERROR:", e)
        sys.exit(1)

    df["time"] = pd.to_datetime(df["time"])

    errors = (
        check_duplicates(df)
        + check_cities(df)
        + check_ranges(df)
        + check_missing_share(df)
        + check_freshness(df)
    )
    warnings = find_gaps(df)

    print(f"Checked {len(df)} rows for {df['city'].nunique()} cities")
    for w in warnings:
        print("WARNING:", w)
    for e in errors:
        print("ERROR:", e)

    if errors:
        print(f"{len(errors)} check(s) failed")
        sys.exit(1)
    print("All critical checks passed")


if __name__ == "__main__":
    main()
