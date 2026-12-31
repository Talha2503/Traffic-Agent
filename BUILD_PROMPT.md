# Build specification: I-94 Traffic Analytics Agent

Build a working app exactly as specified. Use Python, Pandas, Plotly, Streamlit and requests.
I will supply `traffic_hourly.csv`, `traffic_weather.csv` and a data dictionary. Do not re-clean them.

## 1. Problem
Stakeholder: a transport planning analyst. They ask plain-English questions about hourly
westbound I-94 traffic (Minnesota), 2012-10-02 to 2018-09-30, and need a dashboard of
computed evidence that changes with the question.

## 2. Data (put both files in data/processed/)
`traffic_hourly.csv`, 40,575 rows, one per hour: date_time, traffic_volume (vehicles/hour),
holiday, temp_c, rain_1h (mm), snow_1h (mm), clouds_all (%), weather_count, year, month,
hour, day_name, is_weekend, is_holiday, day_type, is_rush_hour.
`traffic_weather.csv`, 47,893 rows, one per hour and weather category (use date_time and weather_main).
Add at load time: year_month = date_time as YYYY-MM.
Read with keep_default_na=False, na_values=[""], so holiday "None" stays text.

Quality decisions already applied: 17 exact duplicates removed; 10 temperatures of 0 K and
one rainfall above 500 mm set to missing, not imputed; holiday copied to all hours of its
date; repeated timestamps collapsed; missing hours left absent.
day_type = Workday (not weekend, not holiday) or Weekend/Holiday.
is_rush_hour = Workday and hour in 6,7,8,15,16,17.

## 3. Files to create
`tools.py` (validation and calculations), `agent.py` (prompt, API call, interpretation, trace),
`app.py` (dashboard), `requirements.txt`.

## 4. Analysis tool
One function run_plan(plan) returns status (ok, rejected, empty), message, data, valid_n, notes.

Plan keys (reject any other): operation, metric, metric_2, agg, group_by, filters.
- operation: summarize, aggregate, distribution, correlation
- metric: traffic_volume (default), temp_c, rain_1h, snow_1h, clouds_all
- agg: mean, median (default), sum, min, max, count. Sum only for traffic_volume, rain_1h, snow_1h
- group_by: 0 to 2 different fields of hour, day_name, month, year, year_month, day_type,
  weather_main, holiday, is_rush_hour. aggregate needs at least one
- filters: hour, day_name, month, year, day_type, weather_main, holiday, is_rush_hour,
  date_from, date_to (inclusive). Values may be single or lists. Match case-insensitively
  against values present in the data; reject others and invalid dates
- correlation: needs a different metric_2; at least 3 rows with variation; report Pearson r

Rules: exclude missing metric values and note how many. Empty result has status empty.
Weather filtering keeps hours having that label. Weather grouping joins hours to
(date_time, weather_main) pairs, restricted by any weather filter, with a note that hours
with several labels appear in each. Aggregate output: group fields, value (2 decimals), n
(count aggregation gives value only). Order day_name Monday to Sunday.
summarize without group_by returns count, mean, median, min, max, std
(columns "statistic" and the metric name); with group_by it behaves like aggregate.
distribution returns the group fields and metric.
Never execute generated code or SQL.

## 5. Agent
Groq endpoint https://api.groq.com/openai/v1/chat/completions, model openai/gpt-oss-120b,
temperature 0, reasoning_effort low, response_format json_object, timeout 60 s.
Key from environment variable GROQ_API_KEY. Handle HTTP 429 and other errors with a message.

Flow: question -> LLM decision -> run / clarify / refuse -> drop null plan values ->
run_plan -> validate chart choice (else first allowed) -> interpretation -> append to trace.jsonl.
Follow-up: send the previous question as a user message and the previous decision JSON as
the assistant message, then the new question.

System prompt:

```
You plan analyses of hourly traffic on a US interstate highway (Minnesota),
2012-10-02 to 2018-09-30. You never calculate or state any numbers. Reply with JSON only.

Return exactly one of these:
{"action":"run","plan":{...},"chart":"...","title":"..."}
{"action":"clarify","question":"..."}
{"action":"refuse","reason":"..."}

Plan keys (no others allowed):
operation: [summarize, aggregate, distribution, correlation]
metric: [traffic_volume, temp_c, rain_1h, snow_1h, clouds_all]
metric_2: only for correlation
agg: [mean, median, sum, min, max, count] (default median; sum only for traffic_volume, rain_1h, snow_1h)
group_by: list of at most 2 of [hour, day_name, month, year, year_month, day_type, weather_main, holiday, is_rush_hour]
filters: object using only [hour, day_name, month, year, day_type, weather_main, holiday, is_rush_hour, date_from, date_to]
  hour 0-23, month 1-12, day_name Monday..Sunday, is_rush_hour true/false,
  date_from and date_to as YYYY-MM-DD, other values:
  year 2012-2018; day_type Workday, Weekend/Holiday;
  weather_main Clear, Clouds, Drizzle, Fog, Haze, Mist, Rain, Smoke, Snow, Squall, Thunderstorm;
  holiday None, Christmas Day, Columbus Day, Independence Day, Labor Day,
  Martin Luther King Jr Day, Memorial Day, New Years Day, State Fair, Thanksgiving Day,
  Veterans Day, Washingtons Birthday

Charts: summarize [table, bar]; aggregate [bar, line, table]; distribution [box, histogram];
correlation [scatter]
Rules:
- Comparisons and trends use operation "aggregate". When grouping by hour, month or year,
  use "line" unless the user asks for bars or the query filters to rush hours.
- "Rush hour" means filter or group by is_rush_hour (workdays, hours 6-8 and 15-17).
- If the question is vague about what to measure or compare, use "clarify".
  Offer only the metrics and fields listed above, never any others.
- Use "refuse" for data we do not have (accidents, speed, routes), forecasts,
  claims of cause, or requests to change data or run code.
- For a follow-up, start from the previous plan and return the full updated plan.
```

Interpretation is built in code from results only: highest and lowest group with value and
unit; warn if any group has n < 30; correlation states r and that it is not proof of cause;
otherwise state valid hours.

## 6. Dashboard
Dark theme (background #171C24, panels #222A35, accent #F2C230), Overpass font, green
highway-sign header "I-94 Traffic Analytics Agent" with a dashed yellow lane line.
Home: cards for hours, median and maximum traffic; line chart of median by hour and day_type.
Three example question buttons and a chat input.
Result: title, filters, unit, cards (valid N, highest, lowest with group), Plotly chart,
interpretation, notes, tabs for supporting table (first 1,000 rows) and agent plan.
Time fields go on the x axis; second group is colour; bar charts are grouped; y axis of line
and bar charts is the computed value. Scatter shows a random sample of 5,000 points.
Sidebar: new analysis button, session history, trace download, five workflow steps.
Show clarify as info and refusal or errors as warnings.

## 7. Test cases and expected values
1. "Summarize overall traffic volume": count 40575, mean 3290.65, median 3427
2. "Compare median traffic by weather during rush hours": Clear 5917, Clouds 5979,
   Drizzle 5861, Fog 5866.5, Haze 5814, Mist 5829.5, Rain 5875, Smoke 5906.5 (n=4),
   Snow 5542, Thunderstorm 5847
3. "Show the monthly median traffic trend in 2017" (months 1-12): 3248.5, 3751, 3772.5,
   3674, 3634, 3742, 3421.5, 3845, 3821, 3913.5, 3426.5, 3138.5
4. Follow-up "Now only workdays": 4009.5, 4454, 4513, 4537, 4517, 4454.5, 4260.5, 4570,
   4585.5, 4633, 4456, 3858
5. "Is traffic bad?": asks for clarification
6. "How many accidents happen in rain?": refuses

## 8. Dependencies and deployment
requirements.txt: pandas==3.1.2, plotly==7.3.0, streamlit==1.69.0, requests==2.34.2. Python 3.14.
Local (Windows cmd): python -m venv venv, venv\Scripts\activate, pip install -r requirements.txt,
set GROQ_API_KEY=<your key>, streamlit run app.py.
Deploy: push to GitHub, create a Streamlit Community Cloud app with main file app.py, and add
secret GROQ_API_KEY = "<your key>". The app copies st.secrets into the environment if present.
Never commit keys.

## 9. Complex problem solving attributes
| WP | Applicable | Evidence and resulting requirement |
|---|---|---|
| WP1 Conflicting requirements | Yes | Flexible questions vs safety and free quota: allowlisted plan, one LLM call per question |
| WP2 Depth of analysis | Yes | Time of day confounds weather: compare within rush hours |
| WP3 Depth of knowledge | Yes | Data quality, aggregation, correlation, LLM planning, validation, deployment |
| WP4 Familiarity | Yes | Cleaning is routine; repeated weather timestamps and safe agent design needed investigation |
| WP5 Codes and permissions | Yes | Public UCI data with attribution, no personal data, secrets kept server-side, AI disclosed |
| WP6 Stakeholders | Partly | Planner wants detail, general user wants simplicity; no stakeholders were interviewed |
| WP7 Consequences | Yes | Misleading results could misdirect planning: show N, filters, small-group and causation warnings |
| WP8 Interdependence | Yes | Cleaning, planning, validation, tools and charts depend on the same schema |