import html
import json
import os

import plotly.express as px
import streamlit as st

st.set_page_config(page_title="I-94 Traffic Analytics Agent", layout="wide")

try:
    os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]
except (FileNotFoundError, KeyError):
    pass

import agent
import tools

TIME_FIELDS = ["hour", "month", "year_month", "year"]
COLORS = ["#F2C230", "#3FB68B", "#5AA9E6", "#EF6F6C", "#B48EE0", "#F29E4C",
          "#7FD1D8", "#E58FB6", "#A7C957", "#C9CED6", "#8D99F0"]
EXAMPLES = ["Compare median traffic by hour and weather",
            "Show monthly median traffic trend in 2017",
            "Is temperature related to traffic?"]

# Overpass is based on the lettering used on US highway signs
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Overpass:wght@400;600;800&display=swap');
h1, h2, h3, p, label, button, textarea, .sign, .card {font-family: 'Overpass', sans-serif !important;}
.block-container {padding-top: 3.5rem; max-width: 1200px;}
.sign {background: #00674F; border: 3px solid #fff; border-radius: 14px;
       box-shadow: 0 0 0 5px #00674F; padding: 20px 28px; margin: 6px 5px 20px; color: #fff;}
.sign .title {font-size: 2.3rem; font-weight: 800; line-height: 1.15;}
.sign .sub {font-size: 1.05rem; margin-top: 6px;}
.lane {height: 5px; margin-bottom: 22px;
       background: repeating-linear-gradient(90deg, #F2C230 0 42px, transparent 42px 70px);}
.cards {display: flex; flex-wrap: wrap; gap: 14px; margin: 8px 0 16px;}
.card {flex: 1 1 220px; background: #222A35; border-left: 5px solid #F2C230;
       border-radius: 6px; padding: 14px 18px;}
.card .k {color: #AEB7C4; font-size: .95rem;}
.card .v {color: #fff; font-size: 2rem; font-weight: 800;}
.card .d {color: #AEB7C4; font-size: .85rem;}
.finding {background: #173B33; border-radius: 6px; padding: 14px 18px; margin-bottom: 8px;}
</style>"""

def cards(items):
    blocks = "".join(
        f'<div class="card"><div class="k">{html.escape(k)}</div>'
        f'<div class="v">{html.escape(v)}</div><div class="d">{html.escape(d)}</div></div>'
        for k, v, d in items)
    st.markdown(f'<div class="cards">{blocks}</div>', unsafe_allow_html=True)

def style(fig):
    fig.update_layout(template="plotly_dark", colorway=COLORS, height=480,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font_family="Overpass", title_text="", legend_title_text="",
                      margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, width="stretch", theme=None)

def make_chart(plan, data, kind, title):
    px.defaults.color_discrete_sequence = COLORS
    metric = plan.get("metric", "traffic_volume")
    axis = f"{metric} ({tools.METRICS[metric]})"
    groups = sorted(plan.get("group_by") or [], key=lambda g: g not in TIME_FIELDS)
    data = data.copy()
    for g in groups:
        if g not in TIME_FIELDS or g != groups[0]:
            data[g] = data[g].astype(str)
    color = groups[1] if len(groups) > 1 else None

    if kind == "scatter":
        sample = data.sample(min(len(data), 5000), random_state=1)
        return px.scatter(sample, x=plan["metric_2"], y=metric, opacity=0.3, title=title)
    if kind == "box":
        return px.box(data, x=groups[0] if groups else None, y=metric, color=color,
                      title=title, labels={metric: axis})
    if kind == "histogram":
        return px.histogram(data, x=metric, color=groups[0] if groups else None,
                            barmode="overlay", title=title, labels={metric: axis})
    if "value" in data.columns:
        agg = plan.get("agg", "median")
        label = "number of hours" if agg == "count" else f"{agg} {axis}"
        draw = px.line if kind == "line" else px.bar
        extra = {} if kind == "line" else {"barmode": "group"}
        return draw(data, x=groups[0], y="value", color=color, title=title,
                    labels={"value": label}, **extra)
    stats = data[data["statistic"] != "count"]
    return px.bar(stats, x="statistic", y=metric, title=title, labels={metric: axis})

def show(out):
    if out["status"] == "clarify":
        st.info(out["message"])
        return
    if out["status"] != "ok":
        st.warning(f"{out['status'].title()}: {out['message']}")
        return

    decision, result = out["decision"], out["result"]
    plan = {k: v for k, v in decision["plan"].items() if v is not None}
    data, chart = result["data"], out["chart"]
    metric = plan.get("metric", "traffic_volume")
    unit = "hours" if plan.get("agg") == "count" else tools.METRICS[metric]
    title = decision.get("title") or "Analysis"

    st.subheader(title)
    filters = plan.get("filters") or {}
    shown = "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in filters.items())
    st.caption(f"Filters: {shown or 'none'}. Unit: {unit}.")

    items = [("Valid hours (N)", f"{result['valid_n']:,}", "after filters")]
    if "value" in data.columns:
        for name, i in (("Highest value", data["value"].idxmax()),
                        ("Lowest value", data["value"].idxmin())):
            group = ", ".join(f"{g.replace('_', ' ')} {data.loc[i, g]}" for g in plan["group_by"])
            items.append((name, f"{data.loc[i, 'value']:,}", group))
    cards(items)

    if chart != "table":
        style(make_chart(plan, data, chart, title))
    st.markdown(f'<div class="finding">{html.escape(out["message"])}</div>',
                unsafe_allow_html=True)
    for note in result["notes"]:
        st.caption(note)
    table_tab, plan_tab = st.tabs(["Supporting table", "Agent plan"])
    with table_tab:
        st.dataframe(data.head(1000), width="stretch", hide_index=True)
    with plan_tab:
        st.json(decision)

def overview():
    hourly = tools.HOURLY
    cards([("Hours analysed", f"{len(hourly):,}", "one row per hour"),
           ("Median traffic", f"{hourly['traffic_volume'].median():,.0f}", "vehicles per hour"),
           ("Busiest hour recorded", f"{hourly['traffic_volume'].max():,}", "vehicles")])
    st.subheader("A typical day on the road")
    typical = hourly.groupby(["hour", "day_type"], as_index=False)["traffic_volume"].median()
    style(px.line(typical, x="hour", y="traffic_volume", color="day_type", markers=True,
                  color_discrete_sequence=["#3FB68B", "#F2C230"],
                  labels={"traffic_volume": "median vehicles per hour"}))

st.markdown(CSS, unsafe_allow_html=True)
st.markdown('<div class="sign"><div class="title">I-94 Traffic Analytics Agent</div>'
            '<div class="sub">Ask in plain English. The AI plans the analysis and '
            'Pandas computes every number.</div></div><div class="lane"></div>',
            unsafe_allow_html=True)

state = st.session_state
state.setdefault("previous", None)
state.setdefault("latest", None)
state.setdefault("trace", [])

with st.sidebar:
    st.header("Session")
    if st.button("Start new analysis", width="stretch"):
        state.previous, state.latest, state.trace = None, None, []
    for i, item in enumerate(state.trace, 1):
        st.write(f"{i}. {item['question']} ({item['status']})")
    if state.trace:
        st.download_button("Download trace", json.dumps(state.trace, indent=2, default=str),
                           "session_trace.json", width="stretch")
    st.header("How it works")
    st.markdown("1. The AI reads your question\n2. It writes a JSON plan\n"
                "3. The plan is validated\n4. Pandas computes the results\n"
                "5. A chart and table are built")
    st.caption("Data: Metro Interstate Traffic Volume (UCI), Oct 2012 to Sep 2018.")

picked = None
for column, example in zip(st.columns(3), EXAMPLES):
    if column.button(example, width="stretch"):
        picked = example

question = st.chat_input("Ask a question, or a follow-up") or picked
if question:
    with st.spinner("Planning and analysing..."):
        out = agent.answer(question, state.previous)
    state.latest = out
    state.trace.append({"question": question, "status": out["status"],
                        "decision": out["decision"], "message": out["message"]})
    if out["status"] in ("ok", "clarify"):
        state.previous = {"question": question, "decision": out["decision"]}
    st.rerun()

if state.latest:
    st.markdown(f"**Question:** {state.latest['question']}")
    show(state.latest)
else:
    overview()