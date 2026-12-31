# I-94 Traffic Analytics Agent

Ask a question about interstate traffic in plain English and get a dashboard built
from computed results.

**Live app:** https://agentic-traffic-dashboard.streamlit.app/

## Team
- Muhammad Talha
- Abdul Wasay
- Syed Ali Raza

## How it works
1. The LLM (openai/gpt-oss-120b on Groq) turns the question into a JSON plan.
2. `tools.py` validates the plan against an allowlist.
3. Pandas computes the results. The LLM never calculates numbers.
4. Streamlit and Plotly show KPIs, a chart, a table and an interpretation.

No generated code or SQL is executed.

## Files
| File | Purpose |
|---|---|
| `clean.py` | Cleans the raw data and writes the quality log |
| `eda.py` | Engineers features and creates EDA charts |
| `tools.py` | Allowlisted analysis operations and validation |
| `agent.py` | System prompt, LLM call, interpretation and trace |
| `app.py` | Dashboard |
| `run_tests.py` | Six test queries with independent reference values |
| `data/raw` | Original CSV, unchanged |
| `data/processed` | Cleaned tables and quality log |
| `tests` | Test results and screenshots |

## Setup (Windows cmd)
Requires Python 3.14 and a free Groq API key from console.groq.com.

```
git clone https://github.com/Talha2503/Traffic-Agent.git
cd Traffic-Agent
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python clean.py
python eda.py
set GROQ_API_KEY=your_key_here
streamlit run app.py
```

Run the tests with `python run_tests.py`.

## Deployment
On Streamlit Community Cloud, select this repository, branch `main` and file
`app.py`. Add `GROQ_API_KEY = "your_key_here"` under Secrets.

## Limitations
- Historical data (October 2012 to September 2018) with missing periods.
- One highway location, so results do not describe other roads.
- Shows associations, not causes. No forecasting.
- Free API limits can delay or block requests.
- The LLM may misread an unclear question, so check the plan shown in the app.

## AI disclosure
Claude Sonnet 5.6 (Anthropic) was used to generate and debug code and to draft
documentation. openai/gpt-oss-120b (via Groq) interprets questions at runtime.