import urllib.parse

import pandas as pd
import streamlit as st

from funds import copies_index, get_nav, other_plan, percent, pick_fund
from rules import find_rule

st.set_page_config(page_title="What it invests in", layout="wide")
fund, funds = pick_fund()
holds, warning = find_rule(f"{fund['kind']} {fund['fund']}" if copies_index(fund) else fund["kind"])

st.header("What it is allowed to hold")
st.info(f"**{fund['kind']}:** {holds}")
st.write(f"**What to watch for:** {warning}")
st.caption("SEBI rules, 26 February 2026.")

st.header("What it actually moves like")
running = funds[(funds["plan"] == "Direct") & funds["active"]
                & funds["kind"].str.contains("index", case=False) & funds["return_1y"].notna()]
running = running[running["code"] != fund["code"]]
if running.empty or not fund["active"]:
    st.write("Not enough data to compare it with index funds.")
else:
    prices = get_nav(tuple(sorted({int(fund["code"]), *running["code"].astype(int)})))
    weekly = prices.loc[prices.index[-1] - pd.DateOffset(years=2):].resample("W-FRI").last().pct_change(fill_method=None)
    own = weekly[int(fund["code"])]
    others = weekly.drop(columns=int(fund["code"])).dropna(axis=1, thresh=50)
    likeness = others.corrwith(own).dropna().nlargest(5)
    names = funds.set_index("code")["fund"]
    if own.count() < 50 or likeness.empty:
        st.write("It is too new to compare with index funds.")
    else:
        table = pd.DataFrame({
            "Index fund": [names[c] for c in likeness.index], "Match": likeness.values * 100,
            "When that rises 1%, this moves": [own.cov(others[c]) / others[c].var() for c in likeness.index]})
        st.dataframe(table, hide_index=True, column_config={
            "Match": st.column_config.ProgressColumn("How closely they move together", format="%.0f%%",
                                                     min_value=0, max_value=100),
            "When that rises 1%, this moves": st.column_config.NumberColumn(format="%.2f%%")})
        best = likeness.iloc[0]
        if best > 0.97 and not copies_index(fund):
            st.warning(f"It moves almost exactly like {names[likeness.index[0]]}. You may be paying "
                       "extra for an index fund.")
    st.caption("From two years of weekly NAV changes, not its actual holdings.")

st.header("Key facts")
twin = other_plan(fund, funds)
facts = {"Fund house": fund["company"], "Type": f"{fund['group']} · {fund['kind']}", "Plan": fund["plan"],
         "AMFI code": str(fund["code"]), "ISIN": fund["isin"] or "–",
         "First NAV in this data": f"{fund['first_nav']:%d %b %Y}",
         "Ups and downs in a year": percent(fund["risk_3y"]),
         "Worst fall in three years": percent(fund["worst_fall_3y"])}
if twin is not None and pd.notna(twin["return_3y"]) and pd.notna(fund["return_3y"]):
    facts[f"{twin['plan']} plan's 3-year return"] = \
        f"{percent(twin['return_3y'])} a year, against {percent(fund['return_3y'])} for this plan"
st.table(pd.DataFrame(facts.items(), columns=["", " "]).set_index(""))

st.header("See its real holdings")
search = "https://www.google.com/search?" + urllib.parse.urlencode({"q": f"{fund['fund']} factsheet portfolio holdings"})
document = "https://www.google.com/search?" + urllib.parse.urlencode({"q": f"{fund['fund']} scheme information document"})
one, two = st.columns(2)
one.link_button("Find the monthly factsheet", search)
two.link_button("Find the fund's official document", document)
