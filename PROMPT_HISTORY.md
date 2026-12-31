# Prompt history and change log

Development tool: Claude Sonnet 5.6. Runtime model: openai/gpt-oss-120b (Groq).

| # | Request / change | Rationale | Result |
|---|---|---|---|
| 1 | Shared brief and CSV, asked for a step-by-step build | Plan the work | Data issues identified |
| 2 | Cleaning script | Duplicates, repeated timestamps, invalid values | clean.py, two tables, quality log |
| 3 | Features and EDA | Define rush hour from data | eda.py, three findings |
| 4 | Analysis tools | Keep calculations outside the LLM | tools.py with allowlist |
| 5 | Agent | Question to validated JSON plan | agent.py, system prompt v1 |
| 6 | Dashboard | Dynamic charts and follow-ups | app.py |
| 7 | System prompt v2 | Clarification offered "congestion level", which is not in the data; grouped bars were crowded | Restricted offered metrics; line chart rule |
| 8 | Test script | Independent reference values | Six of six tests passed |
| 9 | Visual redesign | Better usability and presentation | Highway theme, example buttons, KPI cards |