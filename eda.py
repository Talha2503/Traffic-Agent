from pathlib import Path
import pandas as pd
import plotly.express as px

OUT = Path("data/processed")
CHARTS = Path("eda_charts")
CHARTS.mkdir(exist_ok=True)

hourly = pd.read_csv(OUT / "traffic_hourly.csv", parse_dates=["date_time"],
                     keep_default_na=False, na_values=[""])
weather = pd.read_csv(OUT / "traffic_weather.csv", parse_dates=["date_time"],
                      keep_default_na=False, na_values=[""])

def add_features(df):
    t = df["date_time"]
    df["year"] = t.dt.year
    df["month"] = t.dt.month
    df["hour"] = t.dt.hour
    df["day_name"] = t.dt.day_name()
    df["is_weekend"] = t.dt.dayofweek >= 5
    df["is_holiday"] = df["holiday"] != "None"
    workday = ~df["is_weekend"] & ~df["is_holiday"]
    df["day_type"] = workday.map({True: "Workday", False: "Weekend/Holiday"})
    df["is_rush_hour"] = workday & df["hour"].isin([6, 7, 8, 15, 16, 17])
    return df

hourly = add_features(hourly)
weather = add_features(weather)
hourly.to_csv(OUT / "traffic_hourly.csv", index=False)
weather.to_csv(OUT / "traffic_weather.csv", index=False)

# Finding 1: hourly pattern on workdays vs weekends/holidays
f1 = hourly.groupby(["day_type", "hour"], as_index=False)["traffic_volume"].median()
px.line(f1, x="hour", y="traffic_volume", color="day_type",
        title="Median vehicles per hour by day type").write_html(CHARTS / "1_hourly.html")
for name, g in f1.groupby("day_type"):
    print(f"\n{name}: top 6 hours")
    print(g.nlargest(6, "traffic_volume")[["hour", "traffic_volume"]].to_string(index=False))

# Finding 2: day of week
order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
f2 = hourly.groupby("day_name")["traffic_volume"].median().reindex(order).reset_index()
px.bar(f2, x="day_name", y="traffic_volume",
       title="Median vehicles per hour by weekday").write_html(CHARTS / "2_weekday.html")
print("\n", f2.to_string(index=False))

# Finding 3: weather, comparing all hours with rush hours only
def by_weather(df):
    return df.groupby("weather_main")["traffic_volume"].agg(["median", "count"])

f3 = by_weather(weather).join(by_weather(weather[weather["is_rush_hour"]]),
                              lsuffix="_all", rsuffix="_rush").reset_index()
px.bar(f3, x="weather_main", y=["median_all", "median_rush"], barmode="group",
       title="Median vehicles per hour by weather").write_html(CHARTS / "3_weather.html")
print("\n", f3.to_string(index=False))