from pathlib import Path
import pandas as pd

RAW = Path("data/raw/10_interstate_traffic_volume.csv")
OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)

log = []

def record(rule, affected, action):
    log.append({"rule": rule, "affected_rows": int(affected), "action": action})

# Keep the text "None" in the holiday column instead of reading it as missing
df = pd.read_csv(RAW, keep_default_na=False, na_values=[""])
raw_rows = len(df)
df["date_time"] = pd.to_datetime(df["date_time"], format="%Y-%m-%d %H:%M:%S")

# 1. Exact duplicate rows
n = df.duplicated().sum()
df = df.drop_duplicates().reset_index(drop=True)
record("Exact duplicate rows", n, "Removed")

# 2. Impossible temperature (0 Kelvin)
bad = df["temp"] <= 0
df.loc[bad, "temp"] = float("nan")
record("Temperature of 0 K", bad.sum(), "Set to missing, not imputed")
df["temp_c"] = (df["temp"] - 273.15).round(2)

# 3. Impossible hourly rainfall
bad = df["rain_1h"] > 500
df.loc[bad, "rain_1h"] = float("nan")
record("rain_1h above 500 mm", bad.sum(), "Set to missing, not imputed")

# 4. Holiday is marked on only some hours of a holiday date
day = df["date_time"].dt.date
named = df[df["holiday"] != "None"]
holiday_map = dict(zip(named["date_time"].dt.date, named["holiday"]))
filled = day.map(holiday_map).fillna("None")
record("Holiday label missing on other hours of the same date",
       (filled != df["holiday"]).sum(), "Label copied to all hours of that date")
df["holiday"] = filled

# 5. Repeated timestamps
conflicts = (df.groupby("date_time")["traffic_volume"].nunique() > 1).sum()
record("Timestamps with conflicting traffic volume", conflicts, "Checked")
record("Extra rows sharing a timestamp", df["date_time"].duplicated().sum(),
       "Collapsed in hourly table")

# Table A: one row per hour and weather category (for weather comparisons)
weather = df.drop_duplicates(["date_time", "weather_main"]).drop(columns="temp")
weather = weather.sort_values(["date_time", "weather_main"])

# Table B: one row per hour (for all other traffic analysis)
hourly = df.groupby("date_time", as_index=False).agg(
    traffic_volume=("traffic_volume", "first"),
    holiday=("holiday", "first"),
    temp_c=("temp_c", "mean"),
    rain_1h=("rain_1h", "max"),
    snow_1h=("snow_1h", "max"),
    clouds_all=("clouds_all", "mean"),
    weather_count=("weather_main", "nunique"),
)
hourly["temp_c"] = hourly["temp_c"].round(2)
hourly["clouds_all"] = hourly["clouds_all"].round(1)

record("Zero traffic volume", (hourly["traffic_volume"] == 0).sum(),
       "Kept and flagged for review")
full_range = pd.date_range(hourly["date_time"].min(), hourly["date_time"].max(), freq="h")
record("Hours absent from the period", len(full_range) - len(hourly),
       "Left absent, not imputed")

# Validation
assert hourly["date_time"].is_unique
assert not weather.duplicated(["date_time", "weather_main"]).any()
assert len(hourly) == df["date_time"].nunique()
assert (hourly["traffic_volume"] >= 0).all()

hourly.to_csv(OUT / "traffic_hourly.csv", index=False)
weather.to_csv(OUT / "traffic_weather.csv", index=False)
pd.DataFrame(log).to_csv(OUT / "quality_log.csv", index=False)

print(pd.DataFrame(log).to_string(index=False))
print(f"\nRaw rows: {raw_rows}")
print(f"Hourly table: {len(hourly)} rows")
print(f"Weather table: {len(weather)} rows")
print("Validation passed")