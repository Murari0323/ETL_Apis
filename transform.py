# transform.py
import json
from pathlib import Path
from typing import List
import pandas as pd
import numpy as np
import glob

RAW_DIR = Path("data/raw")
STAGED_DIR = Path("data/staged")
STAGED_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_CSV = STAGED_DIR / "air_quality_transformed.csv"

# Pollutant column names expected from Open-Meteo hourly block
HOURLY_KEYS = [
    "time",
    "pm10",
    "pm2_5",
    "carbon_monoxide",
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
    "uv_index",
]


def _pm25_to_aqi_label(pm25_value: float) -> str:
    if pd.isna(pm25_value):
        return "Unknown"
    v = float(pm25_value)
    if v <= 50:
        return "Good"
    if v <= 100:
        return "Moderate"
    if v <= 200:
        return "Unhealthy"
    if v <= 300:
        return "Very Unhealthy"
    return "Hazardous"


def _compute_severity(row: pd.Series) -> float:
    # severity = (pm2_5 * 5) + (pm10 * 3) +
    #            (nitrogen_dioxide * 4) + (sulphur_dioxide * 4) +
    #            (carbon_monoxide * 2) + (ozone * 3)
    pm2_5 = row.get("pm2_5", np.nan) or np.nan
    pm10 = row.get("pm10", np.nan) or np.nan
    no2 = row.get("nitrogen_dioxide", np.nan) or np.nan
    so2 = row.get("sulphur_dioxide", np.nan) or np.nan
    co = row.get("carbon_monoxide", np.nan) or np.nan
    o3 = row.get("ozone", np.nan) or np.nan
    # treat NaN as 0 for severity calculation (or you can choose to keep NaN)
    vals = {
        "pm2_5": 0 if pd.isna(pm2_5) else float(pm2_5),
        "pm10": 0 if pd.isna(pm10) else float(pm10),
        "no2": 0 if pd.isna(no2) else float(no2),
        "so2": 0 if pd.isna(so2) else float(so2),
        "co": 0 if pd.isna(co) else float(co),
        "o3": 0 if pd.isna(o3) else float(o3),
    }
    severity = (vals["pm2_5"] * 5) + (vals["pm10"] * 3) + (vals["no2"] * 4) + \
               (vals["so2"] * 4) + (vals["co"] * 2) + (vals["o3"] * 3)
    return severity


def _risk_from_severity(sev: float) -> str:
    if pd.isna(sev):
        return "Unknown"
    if sev > 400:
        return "High Risk"
    if sev > 200:
        return "Moderate Risk"
    return "Low Risk"


def _flatten_one_file(path: str) -> pd.DataFrame:
    """
    Read one raw JSON file (open-meteo response) and return DataFrame rows for that city.
    The Open-Meteo response has structure:
    {
      "hourly": {
         "time": [...],
         "pm10": [...],
         ...
      },
      "latitude": ...,
      "longitude": ...,
      "generationtime_ms": ...,
      "utc_offset_seconds": ...,
    }
    """
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Attempt to figure out city name from filename or top-level fields
    filename = Path(path).name
    city = filename.split("_raw_")[0].replace("_", " ").title()

    hourly = data.get("hourly", {})
    if not hourly:
        # Some responses may have different shape -> attempt to read at top-level 'hourly' or return empty
        return pd.DataFrame()

    times = hourly.get("time", [])
    if not times:
        return pd.DataFrame()

    # build DataFrame by taking each array and aligning by index
    df = pd.DataFrame({k: hourly.get(k, [None] * len(times)) for k in hourly.keys()})
    # ensure time column exists
    if "time" not in df.columns:
        df["time"] = times

    df["city"] = city

    # Normalize column names to match required output
    # Open-Meteo uses pm2_5 or pm2_5 names already; ensure keys exist
    rename_map = {
        "pm2_5": "pm2_5",
        "pm10": "pm10",
        "carbon_monoxide": "carbon_monoxide",
        "nitrogen_dioxide": "nitrogen_dioxide",
        "sulphur_dioxide": "sulphur_dioxide",
        "ozone": "ozone",
        "uv_index": "uv_index",
        "time": "time"
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    # Keep only needed columns (some may be missing)
    keep_cols = ["city", "time", "pm10", "pm2_5", "carbon_monoxide", "nitrogen_dioxide", "sulphur_dioxide", "ozone", "uv_index"]
    for c in keep_cols:
        if c not in df.columns:
            df[c] = pd.NA

    df = df[keep_cols]

    # Convert numeric columns
    numeric_cols = ["pm10", "pm2_5", "carbon_monoxide", "nitrogen_dioxide", "sulphur_dioxide", "ozone", "uv_index"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Convert time column to datetime (assume ISO8601)
    df["time"] = pd.to_datetime(df["time"], errors="coerce")

    # Remove rows where ALL pollutant readings are missing
    df = df.dropna(subset=numeric_cols, how="all")

    if df.empty:
        return df

    # Derived features
    df["aqi_category"] = df["pm2_5"].apply(_pm25_to_aqi_label)
    df["severity"] = df.apply(_compute_severity, axis=1)
    df["risk_classification"] = df["severity"].apply(_risk_from_severity)
    # hour feature
    df["hour"] = df["time"].dt.hour

    return df


def transform_files(file_paths: List[str] = None) -> pd.DataFrame:
    """
    If file_paths is None, will discover all JSON raw files in data/raw/.
    Returns a combined DataFrame and writes CSV to data/staged/air_quality_transformed.csv
    """
    if file_paths is None:
        # pick up all *_raw_*.json files
        file_paths = sorted([str(p) for p in Path("data/raw").glob("*_raw_*.json")])

    frames = []
    for p in file_paths:
        df = _flatten_one_file(p)
        if df is None or df.empty:
            print(f"⚠️ No data in {p}, skipping.")
            continue
        frames.append(df)

    if not frames:
        print("❌ No records to transform. Returning empty DataFrame.")
        combined = pd.DataFrame()
        combined.to_csv(OUTPUT_CSV, index=False)
        return combined

    combined = pd.concat(frames, ignore_index=True)

    # final column order
    cols = ["city", "time", "hour", "pm10", "pm2_5", "carbon_monoxide",
            "nitrogen_dioxide", "sulphur_dioxide", "ozone", "uv_index",
            "aqi_category", "severity", "risk_classification"]
    # ensure columns exist
    for c in cols:
        if c not in combined.columns:
            combined[c] = pd.NA

    combined = combined[cols]

    # Save to staged CSV
    combined.to_csv(OUTPUT_CSV, index=False)
    print(f"💾 Transformed data saved to: {OUTPUT_CSV}")

    return combined
