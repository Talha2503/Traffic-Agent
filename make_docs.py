import json
from pathlib import Path

import pandas as pd

import agent
import tools

# 1. Profile of the raw data
df = pd.read_csv("data/raw/10_interstate_traffic_volume.csv",
                 keep_default_na=False, na_values=[""])
numeric = df.select_dtypes("number")
lines = [f"Records: {len(df)}", f"Columns: {df.shape[1]}",
         "No ID column; date_time is the time key",
         "", "Types:", df.dtypes.to_string(),
         "", "Missing values:", df.isna().sum().to_string(),
         "", "Unique values:", df.nunique().to_string(),
         "", f"Exact duplicate rows: {df.duplicated().sum()}",
         f"Extra rows sharing a timestamp: {df['date_time'].duplicated().sum()}",
         "", "Numeric summary (temp in Kelvin):", numeric.describe().T.to_string(),
         "", "Outliers by the 1.5 x IQR rule (reported, not removed):"]
for col in numeric:
    q1, q3 = numeric[col].quantile([0.25, 0.75])
    low, high = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    lines.append(f"{col}: {((numeric[col] < low) | (numeric[col] > high)).sum()}")
lines += ["(For rain and snow the IQR is zero, so every non-zero value is counted.)"]
Path("data/processed/profile_report.txt").write_text("\n".join(lines), encoding="utf-8")

# 2. Runtime prompt and tool schema, taken directly from the code
schema = {"operation": tools.OPERATIONS, "metric": tools.METRICS, "agg": tools.AGGS,
          "sum_allowed_for": tools.SUMMABLE, "group_by": tools.GROUPS,
          "filters": tools.FILTERS, "charts": agent.CHARTS}
text = (f"# Runtime prompt and tools\n\nModel: {agent.MODEL}, temperature 0\n\n"
        f"## System prompt\n\n```\n{agent.system_prompt()}\n```\n\n"
        f"## Tool schema\n\n```json\n{json.dumps(schema, indent=2, ensure_ascii=False)}\n```\n")
Path("RUNTIME_PROMPTS.md").write_text(text, encoding="utf-8")

print("Saved data/processed/profile_report.txt and RUNTIME_PROMPTS.md")
print("Prompt fix present:", "never any others" in agent.system_prompt())