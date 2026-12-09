"""
Store KPI Dashboard with AI assistant (Streamlit + Google Gemini)

Part 1: KPI dashboard (same as Task 1)
Part 2: Chat with an AI assistant that answers revenue questions.
        The AI does not calculate itself: it calls the Python function
        get_revenue() ("function calling"), and pandas calculates the exact numbers.

The API key is NOT in this code. It is read from Streamlit secrets (see README).
"""

import time

import altair as alt
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

import data
from data import load_orders, revenue_summary

st.set_page_config(page_title="Store KPI Dashboard + AI", page_icon="📊", layout="wide")

df_all = load_orders()
yesterday = df_all["order_date"].max()
REGIONS = sorted(df_all["region"].unique())
CATEGORIES = sorted(df_all["category"].unique())

def bar_chart(data: pd.DataFrame, x: str, y: str, x_title: str) -> None:
    """Bar chart whose y-axis always starts at 0 (st.bar_chart can hide small bars)."""
    chart = alt.Chart(data).mark_bar().encode(
        x=alt.X(f"{x}:N", sort="-y", title=x_title),
        y=alt.Y(f"{y}:Q", title="Revenue (€)", scale=alt.Scale(zero=True)),
        tooltip=[alt.Tooltip(f"{x}:N", title=x_title),
                 alt.Tooltip(f"{y}:Q", title="Revenue (€)", format=",.2f")],
    )
    st.altair_chart(chart, use_container_width=True)


# =====================================================================
# Part 1 - KPI dashboard
# =====================================================================
st.sidebar.header("Dashboard filter")
region = st.sidebar.selectbox("Region", ["All regions"] + REGIONS)
df = df_all if region == "All regions" else df_all[df_all["region"] == region]

st.title("📊 Store KPI Dashboard")
st.caption(f"Yesterday: **{yesterday:%A, %d %B %Y}** · Region: **{region}**")


def kpis(day: pd.Timestamp) -> tuple[float, int, float]:
    d = df[df["order_date"] == day]
    revenue = d["revenue"].sum()
    orders = d["order_id"].nunique()
    return revenue, orders, (revenue / orders if orders else 0.0)


rev, orders, aov = kpis(yesterday)
rev_prev, orders_prev, aov_prev = kpis(yesterday - pd.Timedelta(days=1))
c1, c2, c3 = st.columns(3)
c1.metric("Total revenue", f"€{rev:,.2f}", f"{rev - rev_prev:+,.2f} € vs. day before")
c2.metric("Number of orders", f"{orders:,}", f"{orders - orders_prev:+d} vs. day before")
c3.metric("Average order value", f"€{aov:,.2f}", f"{aov - aov_prev:+,.2f} € vs. day before")

left, right = st.columns(2)
start30 = yesterday - pd.Timedelta(days=29)
last30 = df[df["order_date"].between(start30, yesterday)]
with left:
    st.subheader("Daily revenue – last 30 days")
    daily = (last30.groupby("order_date")["revenue"].sum()
                   .reindex(pd.date_range(start30, yesterday), fill_value=0)
                   .rename_axis("date").reset_index())
    line = alt.Chart(daily).mark_line(point=True).encode(
        x=alt.X("date:T", title="Date", scale=alt.Scale(domain=[start30, yesterday])),
        y=alt.Y("revenue:Q", title="Revenue (€)", scale=alt.Scale(zero=True)),
        tooltip=[alt.Tooltip("date:T", title="Date", format="%a %d %b"),
                 alt.Tooltip("revenue:Q", title="Revenue (€)", format=",.2f")],
    )
    st.altair_chart(line, use_container_width=True)
with right:
    st.subheader("Revenue by product category – last 30 days")
    bar_chart(last30.groupby("category", as_index=False)["revenue"].sum(),
              "category", "revenue", "Category")

st.divider()

# =====================================================================
# Part 2 - AI assistant
# =====================================================================
st.header("🤖 AI assistant")
st.caption("Ask about revenue for any period (e.g. last 30 days, previous week) "
           "and break it down by category or region. Example: "
           "*\"What was the revenue last week by region?\"*")

def get_secret(name: str) -> str | None:
    """Read a value from Streamlit secrets. Returns None if it does not exist."""
    try:
        return st.secrets[name]
    except Exception:                                # no secrets file or key missing
        return None


# Models to try, in this order. The first one that works with the API key is used.
MODELS = [get_secret("GEMINI_MODEL"), "gemini-flash-latest",
          "gemini-2.5-flash", "gemini-3.5-flash"]
MODELS = [m for m in MODELS if m]

SYSTEM_PROMPT = f"""
You are a helpful sales assistant for the manager of an online store.
Today is {(yesterday + pd.Timedelta(days=1)):%A, %Y-%m-%d}; the most recent data is from yesterday ({yesterday:%Y-%m-%d}).
Regions: {", ".join(REGIONS)}. Product categories: {", ".join(CATEGORIES)}.

Rules:
- For ANY question about revenue, orders or average order value, call the get_revenue tool.
  Never invent or estimate numbers yourself.
- Map the user's words to a period: "yesterday" -> yesterday, "last week"/"previous week" -> previous_week,
  "last 7 days" -> last_7_days, "last 30 days"/"last month" (rolling) -> last_30_days,
  "this month" -> this_month, "previous month" -> previous_month. For specific dates use custom.
- To compare categories or regions, use group_by = "category" or "region".
- Answer in the same language as the user. Format money as euros with 2 decimals.
  Mention the exact date range. Use a short markdown table for breakdowns.
- If a question is not about the store data, answer briefly and politely.
"""


def get_revenue(period: str, group_by: str, region: str, category: str,
                start_date: str, end_date: str) -> dict:
    """Get revenue figures of the online store from the order database.

    Args:
        period: One of "yesterday", "last_7_days", "previous_week" (last full Monday-Sunday week),
            "last_30_days", "this_month", "previous_month", "all", "custom".
        group_by: Breakdown of the revenue: "none", "day", "category", "region", "channel" or "product".
        region: "All" or one region name (North, South, East, West) to filter the data.
        category: "All" or one product category name to filter the data.
        start_date: Only for period "custom": first day as YYYY-MM-DD, otherwise "".
        end_date: Only for period "custom": last day as YYYY-MM-DD, otherwise "".

    Returns:
        Total revenue in EUR, number of orders, average order value and an optional breakdown.
    """
    try:
        result = revenue_summary(period or "last_30_days", group_by or "none", region or "All",
                                 category or "All", start_date or "", end_date or "")
    except Exception as e:                           # tell the AI (and the user) what went wrong
        result = {"error": f"{type(e).__name__}: {e}"}
    data.TOOL_RESULTS.append(result)                 # remembered so we can show a table/chart
    return result


def ask_assistant(question: str) -> str:
    """Send the question to Gemini. Gemini may call get_revenue() automatically."""
    client = genai.Client(api_key=get_secret("GEMINI_API_KEY"))
    config = types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT,
                                         tools=[get_revenue], temperature=0.2)
    last_error = None
    for model in MODELS:
        for attempt in range(3):                     # retry: the free tier is sometimes overloaded
            try:
                # The chat object keeps the conversation history, so follow-up questions work.
                if st.session_state.get("chat_model") != model:
                    st.session_state.chat = client.chats.create(model=model, config=config)
                    st.session_state.chat_model = model
                response = st.session_state.chat.send_message(question)
                return response.text or "Sorry, I could not generate an answer."
            except Exception as e:
                last_error = e
                code = getattr(e, "code", None)
                if code in (500, 502, 503, 504):     # server busy -> wait and try again
                    time.sleep(2 * (attempt + 1))
                    continue
                break                                # other errors -> try the next model
        st.session_state.chat_model = None
        if getattr(last_error, "code", None) in (400, 401, 403):
            break                                    # key problem: other models won't help
    code = getattr(last_error, "code", "?")
    detail = str(getattr(last_error, "message", "") or last_error)[:200]
    raise RuntimeError(f"The AI service is not available right now "
                       f"({type(last_error).__name__} {code}: {detail})")


def show_tool_results(results: list[dict]) -> None:
    """Show the exact numbers that the tool calculated as a table and a chart."""
    for r in results:
        if "error" in r:
            st.warning(f"Tool error: {r['error']}")
            continue
        if not r["breakdown"]:
            continue
        table = pd.DataFrame(r["breakdown"]).set_index("group")
        with st.expander(f"📋 Data: {r['start_date']} to {r['end_date']} by {r['group_by']}"):
            st.dataframe(table, use_container_width=True)
            if r["group_by"] == "day":
                st.line_chart(table["revenue_eur"])
            else:
                bar_chart(table.reset_index(), "group", "revenue_eur", r["group_by"].capitalize())


# Chat memory: st.session_state survives the reruns of the script
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        show_tool_results(msg.get("results", []))

if not get_secret("GEMINI_API_KEY"):
    st.info("The AI assistant is not configured yet: add GEMINI_API_KEY to the Streamlit secrets.")
elif question := st.chat_input("Ask about revenue, e.g. 'Revenue by category in the last 30 days?'"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        data.TOOL_RESULTS.clear()
        with st.spinner("Thinking..."):
            try:
                answer = ask_assistant(question)
            except Exception as e:
                answer = f"⚠️ {e}"
        st.markdown(answer)
        results = list(data.TOOL_RESULTS)
        show_tool_results(results)
    st.session_state.messages.append({"role": "assistant", "content": answer, "results": results})
