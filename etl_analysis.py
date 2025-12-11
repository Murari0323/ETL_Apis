# analysis.py
import pandas as pd

def analyze(df):
    if df is None or df.empty:
        return {"error": "No data to analyze"}

    # average severity and pm2_5 per city
    summary = df.groupby("city").agg(
        avg_pm25 = ("pm2_5", "mean"),
        avg_severity = ("severity", "mean"),
        count_hours = ("time", "count")
    ).reset_index()

    # top polluted city by avg_pm25
    top_city = summary.loc[summary["avg_pm25"].idxmax()]["city"]

    report = {
        "summary_per_city": summary.to_dict(orient="records"),
        "most_polluted_city_by_pm2_5": top_city
    }
    return report
