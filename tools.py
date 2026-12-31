import pandas as pd

def _load(name):
    return pd.read_csv(f"data/processed/{name}", parse_dates=["date_time"],
                       keep_default_na=False, na_values=[""])

HOURLY = _load("traffic_hourly.csv")
HOURLY["year_month"] = HOURLY["date_time"].dt.strftime("%Y-%m")
PAIRS = _load("traffic_weather.csv")[["date_time", "weather_main"]]

# Allowlists: anything not listed here is rejected
METRICS = {"traffic_volume": "vehicles per hour", "temp_c": "°C",
           "rain_1h": "mm per hour", "snow_1h": "mm per hour", "clouds_all": "% cloud cover"}
AGGS = ["mean", "median", "sum", "min", "max", "count"]
SUMMABLE = ["traffic_volume", "rain_1h", "snow_1h"]
OPERATIONS = ["summarize", "aggregate", "distribution", "correlation"]
GROUPS = ["hour", "day_name", "month", "year", "year_month", "day_type",
          "weather_main", "holiday", "is_rush_hour"]
FILTERS = ["hour", "day_name", "month", "year", "day_type", "weather_main",
           "holiday", "is_rush_hour", "date_from", "date_to"]
PLAN_KEYS = ["operation", "metric", "metric_2", "agg", "group_by", "filters"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

class PlanError(ValueError):
    pass

def _allowed_values(column):
    if column == "weather_main":
        return sorted(PAIRS["weather_main"].unique().tolist())
    return sorted(HOURLY[column].unique().tolist())

def _clean_values(column, values):
    if not isinstance(values, list):
        values = [values]
    if not values:
        raise PlanError(f"Filter '{column}' has no values")
    allowed = _allowed_values(column)
    lookup = {str(a).lower(): a for a in allowed}
    cleaned = []
    for v in values:
        if str(v).lower() not in lookup:
            raise PlanError(f"Value '{v}' is not available for '{column}'")
        cleaned.append(lookup[str(v).lower()])
    return cleaned

def validate(plan):
    if not isinstance(plan, dict):
        raise PlanError("Plan must be a JSON object")
    unknown = set(plan) - set(PLAN_KEYS)
    if unknown:
        raise PlanError(f"Unknown plan keys: {sorted(unknown)}")
    op = plan.get("operation")
    metric = plan.get("metric", "traffic_volume")
    agg = plan.get("agg", "median")
    group_by = plan.get("group_by") or []
    filters = plan.get("filters") or {}
    if op not in OPERATIONS:
        raise PlanError(f"Unsupported operation: {op}")
    if metric not in METRICS:
        raise PlanError(f"Unknown metric: {metric}")
    if agg not in AGGS:
        raise PlanError(f"Unsupported aggregation: {agg}")
    if agg == "sum" and metric not in SUMMABLE:
        raise PlanError(f"Summing {metric} is not meaningful")
    if not isinstance(group_by, list) or not isinstance(filters, dict):
        raise PlanError("group_by must be a list and filters an object")
    if len(group_by) > 2 or len(set(map(str, group_by))) != len(group_by):
        raise PlanError("Use at most two different grouping fields")
    for g in group_by:
        if g not in GROUPS:
            raise PlanError(f"Unknown grouping field: {g}")
    if op == "aggregate" and not group_by:
        raise PlanError("Aggregate needs at least one grouping field")
    if op == "correlation":
        if plan.get("metric_2") not in METRICS or plan.get("metric_2") == metric:
            raise PlanError("Correlation needs two different known metrics")
    for key in filters:
        if key not in FILTERS:
            raise PlanError(f"Unknown filter: {key}")
    return {"operation": op, "metric": metric, "metric_2": plan.get("metric_2"),
            "agg": agg, "group_by": group_by, "filters": filters}

def apply_filters(df, filters):
    for key, value in filters.items():
        if key in ("date_from", "date_to"):
            try:
                date = pd.Timestamp(value).normalize()
            except (ValueError, TypeError):
                raise PlanError(f"Invalid date: {value}")
            if pd.isna(date):
                raise PlanError(f"Invalid date: {value}")
            if key == "date_from":
                df = df[df["date_time"] >= date]
            else:
                df = df[df["date_time"] < date + pd.Timedelta(days=1)]
        elif key == "weather_main":
            wanted = _clean_values(key, value)
            hours = PAIRS.loc[PAIRS["weather_main"].isin(wanted), "date_time"]
            df = df[df["date_time"].isin(hours)]
        else:
            df = df[df[key].isin(_clean_values(key, value))]
    return df

def run_plan(plan):
    result = {"status": "ok", "message": "", "data": None, "valid_n": 0, "notes": []}
    try:
        p = validate(plan)
        df = apply_filters(HOURLY, p["filters"])
    except PlanError as error:
        result.update(status="rejected", message=str(error))
        return result

    columns = [p["metric"]] + ([p["metric_2"]] if p["operation"] == "correlation" else [])
    before = len(df)
    df = df.dropna(subset=columns)
    if before > len(df):
        result["notes"].append(f"{before - len(df)} hours with missing values excluded")
    if df.empty:
        result.update(status="empty", message="No data matches these filters")
        return result
    result["valid_n"] = len(df)
    metric, group_by = p["metric"], list(p["group_by"])

    if p["operation"] == "correlation":
        other = p["metric_2"]
        if len(df) < 3 or df[metric].nunique() < 2 or df[other].nunique() < 2:
            result.update(status="empty", message="Not enough variation to correlate")
            return result
        r = df[metric].corr(df[other])
        result["data"] = df[[metric, other]]
        result["message"] = f"Pearson r = {r:.3f}"
        result["notes"].append("Correlation does not show cause")
        return result

    if "weather_main" in group_by:
        pairs = PAIRS
        if "weather_main" in p["filters"]:
            wanted = _clean_values("weather_main", p["filters"]["weather_main"])
            pairs = pairs[pairs["weather_main"].isin(wanted)]
        df = df.drop(columns="weather_main", errors="ignore").merge(pairs, on="date_time")
        result["notes"].append("An hour with several weather labels appears in each")

    if p["operation"] == "distribution":
        result["data"] = df[group_by + [metric]]
    elif p["operation"] == "summarize" and not group_by:
        stats = df[metric].agg(["count", "mean", "median", "min", "max", "std"])
        result["data"] = stats.round(2).rename_axis("statistic").reset_index(name=metric)
    else:
        if p["agg"] == "count":
            table = df.groupby(group_by)[metric].count().reset_index(name="value")
        else:
            table = (df.groupby(group_by)[metric].agg([p["agg"], "count"]).reset_index()
                       .rename(columns={p["agg"]: "value", "count": "n"}))
        table["value"] = table["value"].round(2)
        if "day_name" in group_by:
            table["day_name"] = pd.Categorical(table["day_name"], DAYS, ordered=True)
            table = table.sort_values(group_by)
        result["data"] = table
    return result

if __name__ == "__main__":
    tests = [
        {"operation": "summarize"},
        {"operation": "aggregate", "group_by": ["day_type"], "filters": {"hour": [7]}},
        {"operation": "aggregate", "group_by": ["weather_main"], "filters": {"is_rush_hour": True}},
        {"operation": "correlation", "metric_2": "temp_c"},
        {"operation": "aggregate", "metric": "temp_c", "agg": "sum", "group_by": ["month"]},
        {"operation": "summarize", "metric": "accidents"},
    ]
    for t in tests:
        r = run_plan(t)
        print("\nPLAN:", t)
        print(r["status"], "|", r["message"], "| n =", r["valid_n"], r["notes"])
        if r["data"] is not None:
            print(r["data"].head(12).to_string(index=False))