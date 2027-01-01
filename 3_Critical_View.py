import pandas as pd
import streamlit as st

from charts import outcome_range, show
from funds import copies_index, get_nav, index_for, other_plan, pick_fund
from judge import BAD, CHECK, GOOD, judge, staying_power
from news import get_news
from rules import find_rule

st.set_page_config(page_title="Critical view", layout="wide")
fund, funds = pick_fund()
checks, verdict, reason = judge(fund, funds)

box = {"Worth a closer look": st.success, "Hard to justify": st.error, "Closed": st.error}.get(verdict, st.warning)
box(f"**{verdict}.** {reason}")

st.header("The checks")
icons = {GOOD: "✅", CHECK: "🟡", BAD: "❌"}
st.dataframe(pd.DataFrame([{"Question": q, "Result": f"{icons.get(r, '➖')} {r}", "Detail": d} for q, r, d in checks]),
             hide_index=True, column_config={"Detail": st.column_config.TextColumn(width="large")})

st.header("The case against it")
points = [find_rule(fund["kind"])[1]]
power = staying_power(fund, funds)
if power and not copies_index(fund):
    label, again, total = power
    points.append(f"**Past winners are a weak guide.** Among {label}, {again} of {total} top-quarter results "
                  f"({again / total:.0%}) were followed by another one the next year. Luck would give about 25%.")
twin = other_plan(fund, funds)
if fund["plan"] == "Regular" and twin is not None and pd.notna(twin["return_3y"]) and pd.notna(fund["return_3y"]):
    gap = twin["return_3y"] - fund["return_3y"]
    if gap > 0:
        cost = 100_000 * ((1 + fund["return_3y"] + gap) ** 10 - (1 + fund["return_3y"]) ** 10)
        points.append(f"**You are paying for the Regular plan.** If this gap and return lasted, ₹1 lakh would end up "
                      f"about ₹{cost:,.0f} smaller after ten years than in the Direct plan.")
st.markdown("\n".join(f"- {p}" for p in points))

index = index_for(fund, funds)
if index is not None:
    st.header("The cheaper alternative")
    st.write(f"**{index['fund']}** (Direct plan) copies an index at low cost.")

nav = get_nav((int(fund["code"]),))[int(fund["code"])].dropna()
year = (nav / nav.shift(252) - 1).dropna() * 100
if len(year) > 250 and not fund["doubtful"]:
    st.header("What a year has looked like")
    low, middle, high = year.quantile([0.1, 0.5, 0.9])
    show(outcome_range(low, middle, high),
         f"It lost money in {(year < 0).mean():.0%} of all one-year periods in this data",
         "Eight in ten one-year results fell inside this bar. This is the past, not a forecast.", height=230)

st.header("What the fund house is predicting")
house = fund["company"].replace("Mutual Fund", "").strip()
try:
    stories = get_news(f'"{house}" ("fund manager" OR CIO OR outlook) (expects OR outlook OR forecast OR returns)')
    if stories.empty:
        st.info("No recent stories found.")
    else:
        st.dataframe(stories, hide_index=True, column_config={
            "Date": st.column_config.DateColumn(format="DD MMM YYYY", width="small"),
            "Headline": st.column_config.TextColumn(width="large"),
            "Link": st.column_config.LinkColumn(display_text="Open", width="small")})
except Exception as error:
    st.error(f"News did not load: {error}")
st.markdown("""
**Before you believe a prediction:**
- They earn more when you invest.
- Is it specific enough to be wrong?
- Did last year's prediction come true?
""")
st.caption("These checks use past NAVs and do not predict returns. Student project, not investment advice.")
