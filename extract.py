# extract.py
import os
import json
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

import requests
from dotenv import load_dotenv

load_dotenv()

# Config
RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

MAX_RETRIES = 3
TIMEOUT = 10
SLEEP_BETWEEN_CALLS = 0.5

# Open-Meteo endpoint
API_BASE = "https://air-quality-api.open-meteo.com/v1/air-quality"

# City coordinates
CITIES = {
    "Delhi": {"latitude": 28.7041, "longitude": 77.1025},
    "Mumbai": {"latitude": 19.0760, "longitude": 72.8777},
    "Bengaluru": {"latitude": 12.9716, "longitude": 77.5946},
    "Hyderabad": {"latitude": 17.3850, "longitude": 78.4867},
    "Kolkata": {"latitude": 22.5726, "longitude": 88.3639},
}

# pollutants / hourly fields requested
HOURLY_PARAMS = [
    "pm10",
    "pm2_5",
    "carbon_monoxide",
    "nitrogen_dioxide",
    "ozone",
    "sulphur_dioxide",
    "uv_index",
]


logging.basicConfig(filename="logs/etl.log", level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")


def _now_ts() -> str:
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")


def _save_raw(payload: Any, city: str) -> str:
    ts = _now_ts()
    filename = f"{city.replace(' ', '_').lower()}_raw_{ts}.json"
    path = RAW_DIR / filename
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception:
        # fallback to text
        alt = RAW_DIR / f"{city.replace(' ', '_').lower()}_raw_{ts}.txt"
        with open(alt, "w", encoding="utf-8") as f:
            f.write(repr(payload))
        return str(alt.resolve())
    return str(path.resolve())


def _fetch_for_city(city: str, lat: float, lon: float, max_retries: int = MAX_RETRIES) -> Dict[str, Optional[str]]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(HOURLY_PARAMS),
        # you can add &timezone=UTC or local if desired
    }

    attempt = 0
    last_error = None
    while attempt < max_retries:
        attempt += 1
        try:
            resp = requests.get(API_BASE, params=params, timeout=TIMEOUT)
            resp.raise_for_status()
            payload = resp.json()
            saved = _save_raw(payload, city)
            logging.info(f"SUCCESS: {city} fetched, saved -> {saved}")
            print(f"✅ [{city}] fetched and saved to: {saved}")
            return {"city": city, "success": True, "raw_path": saved}
        except requests.RequestException as e:
            last_error = str(e)
            logging.warning(f"[{city}] attempt {attempt} failed: {e}")
            print(f"⚠️ [{city}] attempt {attempt}/{max_retries} failed: {e}")
        except Exception as e:
            last_error = str(e)
            logging.error(f"[{city}] unexpected error: {e}")
            print(f"⚠️ [{city}] unexpected error: {e}")

        backoff = 2 ** (attempt - 1)
        print(f"⏳ [{city}] retrying in {backoff}s ...")
        time.sleep(backoff)

    logging.error(f"[{city}] failed after {max_retries} attempts. Last error: {last_error}")
    print(f"❌ [{city}] failed after {max_retries} attempts.")
    return {"city": city, "success": False, "error": last_error}


def fetch_all_cities() -> List[Dict[str, Optional[str]]]:
    results = []
    for city, coords in CITIES.items():
        time.sleep(SLEEP_BETWEEN_CALLS)
        res = _fetch_for_city(city, coords["latitude"], coords["longitude"])
        results.append(res)
    return results


if __name__ == "__main__":
    print("Starting extraction (Open-Meteo)...")
    out = fetch_all_cities()
    print("Extraction finished. Summary:")
    for r in out:
        if r.get("success"):
            print(f" - {r['city']}: saved -> {r['raw_path']}")
        else:
            print(f" - {r['city']}: ERROR -> {r.get('error')}")
