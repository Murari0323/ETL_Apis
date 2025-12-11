# run_pipeline.py
from extract import fetch_all_cities
from transform import transform_files
from etl_analysis import analyze
from load import load_to_supabase
import pprint

def run_pipeline():
    print("\n🔵 STEP 1: Extracting...")
    extract_results = fetch_all_cities()

    print("\n🟢 STEP 2: Transforming...")
    df = transform_files()  # automatically picks up files in data/raw

    print("\n🟡 STEP 3: Loading (optional)...")
    if not df.empty:
        csv_path = "data/staged/air_quality_transformed.csv"
        # only attempt supabase load if env exists
        load_to_supabase(csv_path)
    else:
        print("No transformed records to load.")

    print("\n🟠 STEP 4: Analysis...")
    report = analyze(df)
    pprint.pprint(report)

    print("\n✅ Pipeline finished.")

if __name__ == "__main__":
    run_pipeline()
