import json
import time
from pathlib import Path

import pandas as pd

import agent

# Reference values: calculated from the RAW file, without using tools.py or clean.py
raw = pd.read_csv("data/raw/10_interstate_traffic_volume.csv",
                  keep_default_na=False, na_values=[""])
raw["date_time"] = pd.to_datetime(raw["date_time"])
holiday_dates = set(raw.loc[raw["holiday"] != "None", "date_time"].dt.date)
ref = raw.drop_duplicates("date_time").copy()
t = ref["date_time"]
workday = (t.dt.day_of_week < 5) & ~t.dt.date.isin(holiday_dates)
rush = workday & t.dt.hour.isin([6, 7, 8, 15, 16, 17])

def rounded(values):
    return [round(float(v), 2) for v in values]

# 1. Summary
v = ref["traffic_volume"]
expected_1 = rounded([len(v), v.mean(), v.median()])

# 2. Weather comparison in rush hours
rush_rows = raw[raw["date_time"].isin(ref.loc[rush, "date_time"])]
pairs = rush_rows.drop_duplicates(["date_time", "weather_main"])
expected_2 = rounded(pairs.groupby("weather_main")["traffic_volume"].median())

# 3 and 4. Monthly trend in 2017, then workdays only
def monthly(mask):
    part = ref[mask & (t.dt.year == 2017)]
    return rounded(part.groupby(part["date_time"].dt.month)["traffic_volume"].median())

expected_3 = monthly(t.notna())
expected_4 = monthly(workday)

def summary_values(data):
    stats = data.set_index("statistic")["traffic_volume"]
    return rounded([stats["count"], stats["mean"], stats["median"]])

def table_values(data):
    return rounded(data["value"])

CASES = [
    ("KPI summary", "Summarize overall traffic volume", "ok", expected_1, summary_values),
    ("Grouped comparison", "Compare median traffic by weather during rush hours",
     "ok", expected_2, table_values),
    ("Trend", "Show the monthly median traffic trend in 2017", "ok", expected_3, table_values),
    ("Follow-up", "Now only workdays", "ok", expected_4, table_values),
    ("Ambiguous", "Is traffic bad?", "clarify", None, None),
    ("Unsupported", "How many accidents happen in rain?", "refused", None, None),
]

rows, previous = [], None
for name, question, status, expected, extract in CASES:
    out = agent.answer(question, previous if name == "Follow-up" else None)
    actual = None
    if out["status"] == "ok" and extract:
        try:
            actual = extract(out["result"]["data"])
        except KeyError as error:
            actual = f"missing column {error}"
    passed = out["status"] == status and (expected is None or actual == expected)
    rows.append({"test": name, "query": question, "expected_status": status,
                 "actual_status": out["status"], "expected": expected, "actual": actual,
                 "result": "PASS" if passed else "FAIL",
                 "plan": json.dumps(out["decision"]), "message": out["message"]})
    print(f"{rows[-1]['result']}  {name}: {out['status']}")
    if not passed:
        print("   expected:", expected, "\n   actual:  ", actual, "\n  ", out["message"])
    if out["status"] == "ok":
        previous = {"question": question, "decision": out["decision"]}
    time.sleep(8)  # stay inside the free API rate limit

Path("tests").mkdir(exist_ok=True)
pd.DataFrame(rows).to_csv("tests/test_results.csv", index=False)
print("Saved tests/test_results.csv")