# Data dictionary

Source: UCI Metro Interstate Traffic Volume (dataset 492), instructor-supplied CSV.

## Files
- `data/raw/10_interstate_traffic_volume.csv`: original, 48,204 rows, 9 columns
- `data/processed/traffic_hourly.csv`: one row per hour, 40,575 rows
- `data/processed/traffic_weather.csv`: one row per hour and weather category, 47,893 rows

## Fields
| Field | Unit / values | Meaning |
|---|---|---|
| date_time | YYYY-MM-DD HH:MM:SS | Hour of the record |
| traffic_volume | vehicles per hour | Traffic count |
| holiday | name or "None" | Holiday, copied to every hour of that date |
| temp (raw only) | Kelvin | Temperature |
| temp_c | °C | temp - 273.15; 0 K treated as missing |
| rain_1h | mm | Rain in the hour; values above 500 treated as missing |
| snow_1h | mm | Snow in the hour |
| clouds_all | % | Cloud cover |
| weather_main | category | Weather group (raw and weather table) |
| weather_description | text category | Detailed label (raw and weather table) |
| weather_count | integer | Distinct weather categories in the hour (hourly table) |

## Engineered features
| Feature | Formula |
|---|---|
| year, month, hour, day_name | Taken from date_time |
| is_weekend | Saturday or Sunday |
| is_holiday | holiday is not "None" |
| day_type | "Workday" if not weekend and not holiday, else "Weekend/Holiday" |
| is_rush_hour | Workday and hour in 6, 7, 8, 15, 16, 17 |