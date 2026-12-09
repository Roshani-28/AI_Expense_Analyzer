"""Dashboard charts for SpendWise (Plotly based).

Usage in app.py (Dashboard page):
    import charts
    charts.render_dashboard_charts(transactions)

`transactions` is the list returned by database.get_transactions(uid):
(id, user_id, type, amount, category, description, date)
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ---------- theme ----------
PURPLE = "#8b72e8"
PURPLE_DARK = "#7055cf"
PEACH = "#f4b8a8"
PALETTE = ["#8b72e8", "#b9a9f7", "#f4b8a8", "#cfe8c9", "#a7c7f2", "#f2d6a2"]
TEXT = "#302b45"
GRID = "rgba(112,85,207,0.12)"


def _money(v):
    return f"₹{float(v):,.0f}"


def _short(v):
    v = float(v)
    if abs(v) >= 1e7:
        return f"₹{v/1e7:.1f}Cr"
    if abs(v) >= 1e5:
        return f"₹{v/1e5:.1f}L"
    if abs(v) >= 1e3:
        return f"₹{v/1e3:.1f}K"
    return f"₹{v:.0f}"


def _base_layout(fig, height=320, title=None):
    fig.update_layout(
        height=height,
        title=dict(text=title, font=dict(size=16, color=TEXT)) if title else None,
        margin=dict(l=10, r=10, t=45 if title else 10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT),
        legend=dict(orientation="h", y=-0.15),
    )
    return fig


def build_df(transactions):
    df = pd.DataFrame(
        transactions,
        columns=["id", "user_id", "type", "amount", "category", "description", "date"],
    )
    if df.empty:
        return df
    df["amount"] = df["amount"].astype(float)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    df["month"] = df["date"].dt.strftime("%Y-%m")
    return df


def _monthly(df):
    m = (
        df.pivot_table(index="month", columns="type", values="amount",
                       aggfunc="sum", fill_value=0)
        .sort_index()
    )
    for col in ("Income", "Expense"):
        if col not in m.columns:
            m[col] = 0.0
    return m


# ---------- individual charts ----------

def balance_over_time(df):
    m = _monthly(df)
    balance = (m["Income"] - m["Expense"]).cumsum()

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=balance.index, y=balance.values,
        mode="lines+markers",
        line=dict(color=PURPLE, width=3, shape="spline"),
        marker=dict(size=7),
        fill="tozeroy", fillcolor="rgba(139,114,232,0.15)",
        hovertemplate="%{x}<br>Balance: ₹%{y:,.0f}<extra></extra>",
    ))

    peak = balance.idxmax()
    fig.add_trace(go.Scatter(
        x=[peak], y=[balance[peak]], mode="markers",
        marker=dict(size=12, color="#4fc3f7", line=dict(color="white", width=2)),
        hoverinfo="skip", showlegend=False,
    ))
    fig.add_annotation(
        x=peak, y=balance[peak], text=_short(balance[peak]),
        showarrow=True, arrowhead=0, ay=-35,
        font=dict(color=TEXT, size=13),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID, tickprefix="₹")
    return _base_layout(fig, height=340, title="Balance Over Time")


def spending_donut(df):
    exp = df[df["type"] == "Expense"].groupby("category")["amount"].sum()
    fig = go.Figure(go.Pie(
        labels=exp.index, values=exp.values, hole=0.62,
        marker=dict(colors=PALETTE, line=dict(color="white", width=2)),
        textinfo="percent",
        hovertemplate="%{label}<br>₹%{value:,.0f} (%{percent})<extra></extra>",
    ))
    return _base_layout(fig, title="Spending Breakdown")


def income_vs_expense(df):
    m = _monthly(df)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=m.index, y=m["Income"], name="Income",
                         marker_color=PURPLE))
    fig.add_trace(go.Bar(x=m.index, y=m["Expense"], name="Expense",
                         marker_color=PEACH))
    fig.update_layout(barmode="group", bargap=0.25)
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID, tickprefix="₹")
    return _base_layout(fig, title="Income vs Expenses")


def render_top_categories(df, n=4):
    exp = df[df["type"] == "Expense"].groupby("category")["amount"].sum()
    exp = exp.sort_values(ascending=False)
    total = exp.sum()

    st.markdown("**Top Categories**")
    if total <= 0:
        st.info("No expenses yet.")
        return
    for cat, amt in exp.head(n).items():
        pct = amt / total * 100
        a, b = st.columns([3, 1])
        a.write(cat)
        b.write(f"**{pct:.0f}%**")
        st.progress(min(pct, 100) / 100)


# =========================================================
# ANALYTICS PAGE CHARTS
# =========================================================

def category_bar_h(df):
    exp = (df[df["type"] == "Expense"].groupby("category")["amount"]
           .sum().sort_values())
    fig = go.Figure(go.Bar(
        x=exp.values, y=exp.index, orientation="h",
        marker_color=PURPLE,
        text=[_short(v) for v in exp.values], textposition="outside",
        hovertemplate="%{y}<br>₹%{x:,.0f}<extra></extra>",
    ))
    fig.update_xaxes(gridcolor=GRID, tickprefix="₹")
    fig.update_yaxes(showgrid=False)
    return _base_layout(fig, height=360, title="Expense by Category")


def income_donut(df):
    inc = df[df["type"] == "Income"].groupby("category")["amount"].sum()
    fig = go.Figure(go.Pie(
        labels=inc.index, values=inc.values, hole=0.62,
        marker=dict(colors=PALETTE, line=dict(color="white", width=2)),
        textinfo="percent",
        hovertemplate="%{label}<br>₹%{value:,.0f} (%{percent})<extra></extra>",
    ))
    return _base_layout(fig, title="Income Sources")


def weekday_spending(df):
    exp = df[df["type"] == "Expense"].copy()
    exp["day"] = exp["date"].dt.day_name()
    order = ["Monday", "Tuesday", "Wednesday", "Thursday",
             "Friday", "Saturday", "Sunday"]
    s = exp.groupby("day")["amount"].sum().reindex(order, fill_value=0)
    fig = go.Figure(go.Bar(
        x=[d[:3] for d in s.index], y=s.values, marker_color=PEACH,
        hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>",
    ))
    fig.update_yaxes(gridcolor=GRID, tickprefix="₹")
    fig.update_xaxes(showgrid=False)
    return _base_layout(fig, title="Spending by Weekday")


def render_analytics_charts(transactions):
    df = build_df(transactions)

    if df.empty or not (df["type"] == "Expense").any():
        return False

    # Category share (donut) lives here only. Exact amounts are in the
    # Category Table below, so no second category chart is needed.
    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container(border=True):
            st.plotly_chart(spending_donut(df), use_container_width=True)
    with c2:
        with st.container(border=True):
            st.plotly_chart(weekday_spending(df), use_container_width=True)
    with c3:
        with st.container(border=True):
            if (df["type"] == "Income").any():
                st.plotly_chart(income_donut(df), use_container_width=True)
            else:
                st.info("Add income to see income sources.")
    return True


# =========================================================
# MONTHLY ANALYSIS PAGE CHARTS
# =========================================================

def monthly_trend(df, prediction=None):
    m = _monthly(df)
    months = list(m.index)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=months, y=m["Expense"], mode="lines+markers", name="Expense",
        line=dict(color=PURPLE, width=3, shape="spline"),
        fill="tozeroy", fillcolor="rgba(139,114,232,0.15)",
        hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>",
    ))

    if prediction is not None and months:
        last_y, last_x = float(m["Expense"].iloc[-1]), months[-1]
        p = pd.Period(last_x, freq="M") + 1
        fig.add_trace(go.Scatter(
            x=[last_x, str(p)], y=[last_y, prediction],
            mode="lines+markers", name="AI Prediction",
            line=dict(color="#e57373", width=3, dash="dash"),
            marker=dict(size=10, symbol="diamond"),
            hovertemplate="%{x}<br>Predicted ₹%{y:,.0f}<extra></extra>",
        ))

    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID, tickprefix="₹")
    return _base_layout(fig, height=340, title="Monthly Expense Trend + Prediction")


def savings_rate(df):
    m = _monthly(df)
    inc = m["Income"].replace(0, float("nan"))
    rate = ((m["Income"] - m["Expense"]) / inc * 100).fillna(0)
    colors = [PURPLE if v >= 0 else "#e57373" for v in rate.values]
    fig = go.Figure(go.Bar(
        x=rate.index, y=rate.values, marker_color=colors,
        hovertemplate="%{x}<br>%{y:.1f}% saved<extra></extra>",
    ))
    fig.update_yaxes(gridcolor=GRID, ticksuffix="%")
    fig.update_xaxes(showgrid=False)
    return _base_layout(fig, title="Monthly Savings Rate (%)")


def category_by_month(df, top=5):
    exp = df[df["type"] == "Expense"]
    top_cats = (exp.groupby("category")["amount"].sum()
                .sort_values(ascending=False).head(top).index)
    p = (exp[exp["category"].isin(top_cats)]
         .pivot_table(index="month", columns="category", values="amount",
                      aggfunc="sum", fill_value=0).sort_index())
    fig = go.Figure()
    for i, c in enumerate(p.columns):
        fig.add_trace(go.Bar(x=p.index, y=p[c], name=c,
                             marker_color=PALETTE[i % len(PALETTE)]))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(gridcolor=GRID, tickprefix="₹")
    fig.update_xaxes(showgrid=False)
    return _base_layout(fig, title="Top Categories by Month")


def render_monthly_charts(transactions, prediction=None):
    df = build_df(transactions)

    if df.empty:
        return

    with st.container(border=True):
        st.plotly_chart(monthly_trend(df, prediction), use_container_width=True)

    # Note: Income vs Expenses is on the Dashboard, so not repeated here.
    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.plotly_chart(savings_rate(df), use_container_width=True)
    with c2:
        with st.container(border=True):
            st.plotly_chart(category_by_month(df), use_container_width=True)


# =========================================================
# SMART INSIGHTS PAGE CHARTS (UNUSUAL EXPENSES)
# =========================================================

def unusual_scatter(df, limit):
    exp = df[df["type"] == "Expense"].sort_values("date")
    normal = exp[exp["amount"] <= limit]
    odd = exp[exp["amount"] > limit]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=normal["date"], y=normal["amount"], mode="markers", name="Normal",
        marker=dict(color=PURPLE, size=8, opacity=0.6),
        customdata=normal[["category", "description"]].fillna(""),
        hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]}: ₹%{y:,.0f}"
                      "<br>%{customdata[1]}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=odd["date"], y=odd["amount"], mode="markers", name="Unusual",
        marker=dict(color="#e53935", size=13, symbol="diamond",
                    line=dict(color="white", width=1.5)),
        customdata=odd[["category", "description"]].fillna(""),
        hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]}: ₹%{y:,.0f}"
                      "<br>%{customdata[1]}<extra></extra>",
    ))
    fig.add_hline(
        y=limit, line_dash="dash", line_color="#e57373",
        annotation_text=f"Normal limit {_short(limit)}",
        annotation_position="top left",
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor=GRID, tickprefix="₹")
    return _base_layout(fig, height=360,
                        title="Expenses Over Time (red = unusual)")


def expense_histogram(df, limit):
    exp = df[df["type"] == "Expense"]
    fig = go.Figure(go.Histogram(
        x=exp["amount"], nbinsx=25, marker_color=PURPLE, opacity=0.85,
        hovertemplate="₹%{x}<br>%{y} transactions<extra></extra>",
    ))
    fig.add_vline(x=limit, line_dash="dash", line_color="#e57373",
                  annotation_text="Limit")
    fig.update_xaxes(tickprefix="₹")
    fig.update_yaxes(gridcolor=GRID)
    return _base_layout(fig, title="How Your Expenses Are Spread")


def render_unusual_charts(transactions, limit):
    df = build_df(transactions)
    if df.empty or limit is None:
        return

    c1, c2 = st.columns([3, 2])
    with c1:
        with st.container(border=True):
            st.plotly_chart(unusual_scatter(df, limit), use_container_width=True)
    with c2:
        with st.container(border=True):
            st.plotly_chart(expense_histogram(df, limit), use_container_width=True)


# ---------- full layout ----------

def render_dashboard_charts(transactions):
    df = build_df(transactions)

    if df.empty:
        st.info("Add transactions to see charts.")
        return

    income = df.loc[df["type"] == "Income", "amount"].sum()
    expense = df.loc[df["type"] == "Expense", "amount"].sum()
    has_expense = (df["type"] == "Expense").any()

    # Big balance + line chart
    with st.container(border=True):
        st.caption("Total Balance")
        st.markdown(f"## {_money(income - expense)}")
        st.plotly_chart(balance_over_time(df), use_container_width=True)

    # Dashboard = quick overview only. The spending donut lives on the
    # Analytics page, where category analysis belongs.
    c1, c2 = st.columns([3, 2])

    with c1:
        with st.container(border=True):
            st.plotly_chart(income_vs_expense(df), use_container_width=True)

    with c2:
        with st.container(border=True):
            render_top_categories(df)