# load.py
import os
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

def load_to_supabase(csv_path: str):
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("Supabase credentials not provided in .env — skipping load to Supabase.")
        return

    from supabase import create_client
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

    df = pd.read_csv(csv_path)
    records = df.to_dict(orient="records")

    batch_size = 100
    for i in range(0, len(records), batch_size):
        batch = records[i:i+batch_size]
        res = supabase.table("air_quality_data").insert(batch).execute()
        print(f"Inserted batch {i//batch_size + 1}, status: {res.status_code if hasattr(res,'status_code') else 'ok'}")

    print("✅ Loaded data into Supabase.")
