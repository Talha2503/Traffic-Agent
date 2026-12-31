import json
import os
from datetime import datetime

import requests

import tools

URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
CHARTS = {"summarize": ["table", "bar"], "aggregate": ["bar", "line", "table"],
          "distribution": ["box", "histogram"], "correlation": ["scatter"]}

def system_prompt():
    values = {c: tools._allowed_values(c) for c in ["year", "weather_main", "holiday", "day_type"]}
    return f"""You plan analyses of hourly traffic on a US interstate highway (Minnesota),
2012-10-02 to 2018-09-30. You never calculate or state any numbers. Reply with JSON only.

Return exactly one of these:
{{"action":"run","plan":{{...}},"chart":"...","title":"..."}}
{{"action":"clarify","question":"..."}}
{{"action":"refuse","reason":"..."}}

Plan keys (no others allowed):
operation: {tools.OPERATIONS}
metric: {list(tools.METRICS)}
metric_2: only for correlation
agg: {tools.AGGS} (default median; sum only for {tools.SUMMABLE})
group_by: list of at most 2 of {tools.GROUPS}
filters: object using only {tools.FILTERS}
  hour 0-23, month 1-12, day_name Monday..Sunday, is_rush_hour true/false,
  date_from and date_to as YYYY-MM-DD, other values: {values}

Charts: {CHARTS}
Rules:
- Comparisons and trends use operation "aggregate". When grouping by hour, month or year,
  use "line" unless the user asks for bars or the query filters to rush hours.
- "Rush hour" means filter or group by is_rush_hour (workdays, hours 6-8 and 15-17).
- If the question is vague about what to measure or compare, use "clarify".
  Offer only the metrics and fields listed above, never any others.
- Use "refuse" for data we do not have (accidents, speed, routes), forecasts,
  claims of cause, or requests to change data or run code.
- For a follow-up, start from the previous plan and return the full updated plan."""

def ask_llm(question, previous=None):
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set")
    messages = [{"role": "system", "content": system_prompt()}]
    if previous:
        messages.append({"role": "user", "content": previous["question"]})
        messages.append({"role": "assistant", "content": json.dumps(previous["decision"])})
    messages.append({"role": "user", "content": question})
    response = requests.post(
        URL, headers={"Authorization": f"Bearer {key}"}, timeout=60,
        json={"model": MODEL, "messages": messages, "temperature": 0,
              "reasoning_effort": "low", "response_format": {"type": "json_object"}})
    if response.status_code == 429:
        raise RuntimeError("Free API limit reached. Wait and try again.")
    if not response.ok:
        raise RuntimeError(f"API error {response.status_code}: {response.text[:200]}")
    return json.loads(response.json()["choices"][0]["message"]["content"])

def interpret(plan, result):
    """Short text built only from computed values."""
    data, op = result["data"], plan["operation"]
    metric = plan.get("metric", "traffic_volume")
    unit = tools.METRICS[metric]
    if op == "correlation":
        return f"{result['message']} between {metric} and {plan['metric_2']}. This is not proof of cause."
    if "value" in data.columns:
        groups = plan["group_by"]
        def label(row):
            return ", ".join(f"{g}={row[g]}" for g in groups)
        high, low = data.loc[data["value"].idxmax()], data.loc[data["value"].idxmin()]
        agg = plan.get("agg", "median")
        unit = "hours" if agg == "count" else unit
        text = (f"Highest {agg}: {label(high)} ({high['value']:,} {unit}). "
                f"Lowest: {label(low)} ({low['value']:,} {unit}).")
        if "n" in data.columns and (data["n"] < 30).any():
            text += " Some groups have fewer than 30 hours, so treat them with caution."
        return text
    return f"Based on {result['valid_n']:,} valid hours ({unit})."

def answer(question, previous=None):
    out = {"question": question, "status": "error", "message": "", "decision": None, "result": None}
    try:
        decision = ask_llm(question, previous)
        out["decision"] = decision
        action = decision.get("action")
        if action == "clarify":
            out.update(status="clarify", message=decision.get("question", "Please be more specific."))
        elif action == "refuse":
            out.update(status="refused", message=decision.get("reason", "Unsupported request."))
        elif action == "run":
            plan = {k: v for k, v in (decision.get("plan") or {}).items() if v is not None}
            result = tools.run_plan(plan)
            out.update(status=result["status"], message=result["message"], result=result)
            if result["status"] == "ok":
                allowed = CHARTS[plan["operation"]]
                out["chart"] = decision.get("chart") if decision.get("chart") in allowed else allowed[0]
                out["message"] = interpret(plan, result)
        else:
            out["message"] = "The model returned an unknown action"
    except (RuntimeError, requests.RequestException, ValueError, KeyError, TypeError,
            AttributeError) as error:
        out["message"] = str(error)
    log_trace(out)
    return out

def log_trace(out):
    result = out["result"] or {}
    entry = {"time": datetime.now().isoformat(timespec="seconds"), "question": out["question"],
             "decision": out["decision"], "status": out["status"], "message": out["message"],
             "valid_n": result.get("valid_n")}
    with open("trace.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, default=str) + "\n")

if __name__ == "__main__":
    previous = None
    while True:
        question = input("\nAsk (or exit): ").strip()
        if question.lower() == "exit":
            break
        if not question:
            continue
        out = answer(question, previous)
        print("Decision:", json.dumps(out["decision"]))
        print(out["status"].upper(), "-", out["message"])
        if out["status"] == "ok":
            print(out["result"]["data"].head(30).to_string(index=False))
        if out["status"] in ("ok", "clarify"):
            previous = {"question": question, "decision": out["decision"]}