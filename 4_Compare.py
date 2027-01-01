import pandas as pd
import streamlit as st

from charts import many_lines, show
from funds import get_nav, pick_many, setup
from judge import judge
from money import likeness

st.set_page_config(page_title="Compare", layout="wide")
st.title("Compare funds")
funds = setup()
chosen = pick_many(funds, "compare")
if len(chosen) < 2:
    st.info("Add at least two funds to compare them.")
    st.stop()

codes = [int(f["code"]) for f in chosen]
labels = {int(f["code"]): f["fund"] for f in chosen}
prices = get_nav(tuple(sorted(codes)))[codes].rename(columns=labels)
start = max(prices[name].first_valid_index() for name in prices)
end = min(prices[name].last_valid_index() for name in prices)
both = prices.loc[start:end].ffill().dropna()
if len(both) < 20:
    st.warning("These funds were not running at the same time for long enough to compare.")
    st.stop()
show(many_lines(both / both.iloc[0] * 10_000), f"₹10,000 invested in each on {both.index[0]:%d %b %Y}",
     "Starts when the newest fund did.", height=420, legend=True)

rows = {}
for fund in chosen:
    verdict = judge(fund, funds)[1]
    percent = lambda value: "–" if pd.isna(value) else f"{value:.1%}"
    rows[fund["fund"]] = {
        "Type": fund["kind"], "1-year return": percent(fund["return_1y"]),
        "3-year return a year": percent(fund["return_3y"]), "5-year return a year": percent(fund["return_5y"]),
        "Ups and downs": percent(fund["risk_3y"]), "Worst fall, 3 years": percent(fund["worst_fall_3y"]),
        "Critical view": verdict}
st.subheader("Side by side")
st.table(pd.DataFrame(rows))
if len({f["kind"] for f in chosen}) > 1:
    st.warning("These are different types of fund, so a higher return may just mean more risk.")

st.subheader("Do they overlap?")
same = likeness(prices)
names = list(same.columns)
pairs = [(same.iloc[i, j], names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))
         if pd.notna(same.iloc[i, j])]
if not pairs:
    st.write("Not enough shared history to tell.")
for match, one, two in sorted(pairs, reverse=True):
    meaning = ("**Nearly the same.** Owning both adds very little." if match > 0.95 else
               "**Quite similar.** They will mostly rise and fall together." if match > 0.8 else
               "**Fairly different.** Owning both spreads your risk.")
    st.write(f"{one} and {two}: {match:.0%} match. {meaning}")
st.caption("From two years of weekly NAV changes, not their actual holdings.")
