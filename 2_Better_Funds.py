import pandas as pd
import streamlit as st

from charts import ranked, risk_map, show
from funds import percent, pick_fund, rivals

st.set_page_config(page_title="Better funds", layout="wide")
fund, funds = pick_fund()
period = st.radio("Compare over", ["1 year", "3 years", "5 years"], index=1, horizontal=True)
years = int(period[0])
column = f"return_{years}y"
group = rivals(fund, funds).dropna(subset=[column])
if pd.isna(fund[column]):
    st.info(f"This fund does not have {period} of usable history. Try a shorter period.")
    st.stop()

better = group[group[column] > fund[column]].sort_values(column, ascending=False)
place = len(better) + 1
st.header(f"{len(better)} of {len(group) - 1} similar funds did better")
a, b, c = st.columns(3)
a.metric("This fund", percent(fund[column]) + (" a year" if years > 1 else ""))
b.metric(f"Typical {fund['kind']} fund", percent(group[column].median()))
c.metric("Its place", f"{place} of {len(group)}")

if better.empty:
    st.success("No similar fund did better over this period.")
else:
    table = pd.DataFrame({
        "Fund": better["fund"], "Return": better[column] * 100, "Ahead by": (better[column] - fund[column]) * 100,
        "Risk": better["risk_3y"] * 100, "Fall": better["worst_fall_3y"] * 100,
        "Calmer": [pd.notna(r) and pd.notna(fund["risk_3y"]) and r < fund["risk_3y"] for r in better["risk_3y"]]})
    calmer = int(table["Calmer"].sum())
    if years > 1 and pd.notna(fund["risk_3y"]):
        if calmer:
            st.write(f"**{calmer} of them also had smaller ups and downs.**")
        else:
            st.write("**None of them had smaller ups and downs.**")
    st.dataframe(table, hide_index=True, column_config={
        "Fund": st.column_config.TextColumn(width="large"),
        "Return": st.column_config.NumberColumn("Return a year" if years > 1 else "Return", format="%.1f%%"),
        "Ahead by": st.column_config.NumberColumn(format="+%.1f pts"),
        "Risk": st.column_config.NumberColumn("Ups and downs", format="%.1f%%", help="Volatility over three years"),
        "Fall": st.column_config.NumberColumn("Worst fall, 3 years", format="%.1f%%"),
        "Calmer": st.column_config.CheckboxColumn("Better with less risk")})

top = pd.concat([group.nlargest(12, column), group[group["code"] == fund["code"]]]).drop_duplicates("code")
show(ranked(top.set_index("fund")[column] * 100, fund["fund"]),
     f"The best {min(12, len(group))} {fund['kind']} funds over {period}, and this one", height=90 + 30 * len(top))

points = group.dropna(subset=["risk_3y", "return_3y"])
if len(points) > 4:
    show(risk_map(pd.DataFrame({"fund": points["fund"], "risk": points["risk_3y"] * 100,
                                "return": points["return_3y"] * 100}), fund["fund"]),
         "Did it earn its return, or just take more risk?",
         "Each dot is a similar fund over three years. Up and to the left is better.",
         height=420)

start = fund["end"] - pd.DateOffset(years=years)
gone = funds[(funds["kind"] == fund["kind"]) & (funds["group"] == fund["group"]) & (funds["plan"] == fund["plan"])
             & ~funds["active"] & (funds["first_nav"] <= start + pd.Timedelta(days=7)) & (funds["last_nav"] > start)]
st.subheader("Before you switch")
st.markdown("- You may owe tax and an exit fee.")
if len(gone):
    st.markdown(f"- **{len(gone)} similar funds closed or merged** during this period and are not in this list.")
if any(word in fund["kind"].lower() for word in ("sector", "thematic", "index", "etf", "fof", "fund of funds")):
    st.warning(f"{fund['kind']} funds can hold very different things, so this ranking "
               "says little about the manager.")
