import pandas as pd
import plotly.graph_objects as go
import streamlit as st

MAIN, SECOND, THIRD, FOURTH = "#7B2FBE", "#0A978A", "#B97A0C", "#2F80D0"
QUIET, INK, SOFT, GRID = "#C6C2D6", "#2B2438", "#6C6580", "#E9E7F2"


def show(fig, title, note="", height=360, legend=False):
    """Apply one clean style and draw the chart under a title that says what it shows."""
    st.markdown(f"**{title}**" + (f"  \n{note}" if note else ""))
    fig.update_layout(
        height=height, showlegend=legend, plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="Montserrat, Segoe UI, Arial", size=13, color=SOFT), bargap=0.3, barcornerradius=4,
        margin=dict(l=10, r=20, t=40 if legend else 15, b=10),
        hoverlabel=dict(bgcolor="white", font=dict(color=INK, size=13)),
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(color=INK)))
    fig.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=QUIET, automargin=True)
    st.plotly_chart(fig, theme=None, width="stretch", config={"displayModeBar": False})


def lines(table, value_format, prefix="", suffix=""):
    """One line for each column: the fund, the index, then the typical fund in grey."""
    fig = go.Figure()
    for name, colour in zip(table.columns, [MAIN, SECOND, QUIET]):
        fig.add_scatter(x=table.index, y=table[name], name=name, mode="lines", line=dict(color=colour, width=2),
                        connectgaps=True, hovertemplate=f"{prefix}%{{y:{value_format}}}{suffix}")
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickprefix=prefix, ticksuffix=suffix, tickformat=value_format)
    fig.update_xaxes(showgrid=False)
    return fig


def area(series):
    """How far below its previous best the fund was on each day."""
    fig = go.Figure(go.Scatter(x=series.index, y=series.values, mode="lines", line=dict(color=MAIN, width=1.5),
                               fill="tozeroy", fillcolor="rgba(123,47,190,0.13)",
                               hovertemplate="%{x|%d %b %Y}: %{y:.1f}%<extra></extra>"))
    fig.update_yaxes(ticksuffix="%", tickformat=".0f")
    fig.update_xaxes(showgrid=False)
    return fig


def pairs(table):
    """Two upright bars for each row, with the values written on them."""
    fig = go.Figure()
    for name, colour in zip(table.columns, [MAIN, QUIET]):
        fig.add_bar(x=[str(row) for row in table.index], y=table[name], name=name, marker_color=colour,
                    texttemplate="%{y:.1f}%", textposition="outside", textfont=dict(color=INK), cliponaxis=False,
                    hovertemplate=f"{name}: %{{y:.1f}}%<extra></extra>")
    low, high = min(table.min().min(), 0), max(table.max().max(), 0)
    room = (high - low) * 0.15 or 1
    fig.update_yaxes(visible=False, range=[low - (room if low < 0 else 0), high + room])
    fig.update_xaxes(type="category", showgrid=False)
    fig.update_layout(barmode="group", bargroupgap=0.08)
    return fig


def ranked(series, highlight, suffix="%"):
    """Sideways bars from best to worst, with one fund picked out."""
    series = series.dropna().sort_values()
    labels = [f"{n if len(n) <= 44 else n[:43] + '…'}  <b>{v:.1f}{suffix}</b>" for n, v in series.items()]
    fig = go.Figure(go.Bar(
        x=series.values, y=list(range(len(series))), orientation="h", customdata=list(series.index),
        marker_color=[MAIN if n == highlight else QUIET for n in series.index],
        hovertemplate=f"%{{customdata}}: %{{x:.1f}}{suffix}<extra></extra>"))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(showgrid=False, zeroline=False, tickvals=list(range(len(series))), ticktext=labels,
                     tickfont=dict(color=INK))
    return fig


def risk_map(table, highlight):
    """Every rival as a dot: further up is a better return, further left is a smoother ride."""
    fig = go.Figure()
    for chosen, colour, size in [(False, QUIET, 9), (True, MAIN, 15)]:
        part = table[(table["fund"] == highlight) == chosen]
        fig.add_scatter(x=part["risk"], y=part["return"], mode="markers", customdata=part["fund"],
                        marker=dict(color=colour, size=size, line=dict(color="white", width=1.5)),
                        hovertemplate="%{customdata}<br>Return %{y:.1f}% a year<br>Ups and downs %{x:.1f}%<extra></extra>")
    row = table[table["fund"] == highlight]
    if len(row):
        fig.add_annotation(x=row["risk"].iloc[0], y=row["return"].iloc[0], text="<b>This fund</b>",
                           showarrow=False, yshift=18, font=dict(color=INK))
    fig.update_xaxes(title="Ups and downs in a year (volatility)", ticksuffix="%")
    fig.update_yaxes(title="Return a year", ticksuffix="%")
    return fig


def outcome_range(low, middle, high):
    """The usual spread of one-year results in the past."""
    fig = go.Figure(go.Bar(x=[high - low], base=[low], y=[""], orientation="h", width=0.35, marker_color=MAIN,
                           hoverinfo="skip"))
    for value, text in [(low, "Poor year"), (middle, "Middle"), (high, "Good year")]:
        fig.add_annotation(x=value, y=0, text=f"{text}<br><b>{value:+.1f}%</b>", showarrow=False, yshift=46,
                           font=dict(color=INK, size=13))
    fig.add_scatter(x=[middle], y=[""], mode="markers", hoverinfo="skip",
                    marker=dict(symbol="line-ns", size=26, line=dict(color="white", width=3)))
    fig.add_vline(x=0, line=dict(color=INK, width=1, dash="dot"))
    edge = max((max(high, 0) - min(low, 0)) * 0.12, 1)
    fig.update_xaxes(ticksuffix="%", range=[min(low, 0) - edge, max(high, 0) + edge])
    fig.update_yaxes(visible=False, range=[-0.5, 1])
    return fig


def shares(table):
    """Sideways bars that add up to 100%, one for each type of fund."""
    fig = go.Figure()
    for name, colour in zip(table.columns, [MAIN, SECOND, QUIET]):
        fig.add_bar(x=table[name], y=table.index, name=name, orientation="h", marker_color=colour,
                    marker_line=dict(color="white", width=1.5), texttemplate="%{x:.0f}%", textposition="inside",
                    insidetextanchor="middle", textfont=dict(color=INK if colour == QUIET else "white"),
                    hovertemplate=f"{name}: %{{x:.0f}}%<extra></extra>")
    fig.update_layout(barmode="stack", legend_traceorder="normal")
    fig.update_xaxes(visible=False, range=[0, 100])
    fig.update_yaxes(showgrid=False, autorange="reversed", tickfont=dict(color=INK))
    return fig


def many_lines(table, prefix="₹"):
    """Up to four funds on one chart."""
    fig = go.Figure()
    for name, colour in zip(table.columns, [MAIN, SECOND, THIRD, FOURTH]):
        fig.add_scatter(x=table.index, y=table[name], name=name, mode="lines", line=dict(color=colour, width=2),
                        connectgaps=True, hovertemplate=f"{prefix}%{{y:,.0f}}")
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickprefix=prefix, tickformat=",.0f")
    fig.update_xaxes(showgrid=False)
    return fig
