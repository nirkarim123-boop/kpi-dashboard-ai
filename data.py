"""
Data layer: loads the dummy orders and calculates revenue figures with pandas.

This file has no Streamlit code, so the same functions are used by
the dashboard (app.py) and by the AI assistant (as a "tool").
"""

from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA_FILE = Path(__file__).parent / "orders.csv"

PERIODS = ["yesterday", "last_7_days", "previous_week", "last_30_days",
           "this_month", "previous_month", "all", "custom"]
GROUPS = ["none", "day", "category", "region", "channel", "product"]

# Results of the AI tool calls for the current question (read by app.py to show tables/charts).
# A plain list in this module is used because the AI library may run the tool outside Streamlit.
TOOL_RESULTS: list[dict] = []


@lru_cache(maxsize=1)
def load_orders() -> pd.DataFrame:
    """Read orders.csv once and shift the dates so the last day is always yesterday."""
    df = pd.read_csv(DATA_FILE, parse_dates=["order_date"])
    yesterday = pd.Timestamp(date.today() - timedelta(days=1))
    df["order_date"] = df["order_date"] + (yesterday - df["order_date"].max())
    return df


def period_to_dates(period: str, start_date: str = "", end_date: str = "") -> tuple[pd.Timestamp, pd.Timestamp]:
    """Translate a period name into a start and end date (both inclusive)."""
    df = load_orders()
    yesterday = df["order_date"].max()
    today = yesterday + pd.Timedelta(days=1)

    if period == "yesterday":
        return yesterday, yesterday
    if period == "last_7_days":
        return yesterday - pd.Timedelta(days=6), yesterday
    if period == "previous_week":                      # last full week, Monday-Sunday
        this_monday = today - pd.Timedelta(days=today.weekday())
        return this_monday - pd.Timedelta(days=7), this_monday - pd.Timedelta(days=1)
    if period == "last_30_days":
        return yesterday - pd.Timedelta(days=29), yesterday
    if period == "this_month":                         # month to date
        return today.replace(day=1), yesterday
    if period == "previous_month":
        first_this_month = today.replace(day=1)
        last_prev = first_this_month - pd.Timedelta(days=1)
        return last_prev.replace(day=1), last_prev
    if period == "custom" and start_date and end_date:
        return pd.Timestamp(start_date), pd.Timestamp(end_date)
    return df["order_date"].min(), yesterday          # "all" or anything unknown


def revenue_summary(period: str, group_by: str = "none", region: str = "All",
                    category: str = "All", start_date: str = "", end_date: str = "") -> dict:
    """Return total revenue, orders, average order value and an optional breakdown."""
    df = load_orders()
    start, end = period_to_dates(period, start_date, end_date)

    d = df[df["order_date"].between(start, end)]
    if region and region != "All":
        d = d[d["region"].str.lower() == region.lower()]
    if category and category != "All":
        d = d[d["category"].str.lower() == category.lower()]

    revenue = float(d["revenue"].sum())
    orders = int(d["order_id"].nunique())
    result = {
        "period": period,
        "start_date": start.strftime("%Y-%m-%d"),
        "end_date": end.strftime("%Y-%m-%d"),
        "region": region or "All",
        "category": category or "All",
        "group_by": group_by,
        "total_revenue_eur": round(revenue, 2),
        "number_of_orders": orders,
        "average_order_value_eur": round(revenue / orders, 2) if orders else 0.0,
        "breakdown": [],
    }

    column = {"day": "order_date", "category": "category", "region": "region",
              "channel": "channel", "product": "product"}.get(group_by)
    if column and not d.empty:
        g = d.groupby(column).agg(revenue=("revenue", "sum"),
                                  orders=("order_id", "nunique"))
        if group_by != "day":
            g = g.sort_values("revenue", ascending=False)
        for key, row in g.iterrows():
            label = key.strftime("%Y-%m-%d") if group_by == "day" else str(key)
            result["breakdown"].append({
                "group": label,
                "revenue_eur": round(float(row["revenue"]), 2),
                "orders": int(row["orders"]),
                "share_of_revenue_pct": round(100 * float(row["revenue"]) / revenue, 1) if revenue else 0.0,
            })
    return result
