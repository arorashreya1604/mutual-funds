import pandas as pd
import streamlit as st

from charts import area, lines, pairs, show
from funds import get_nav, index_for, percent, pick_fund, rivals, year_columns
from judge import judge
from my_space import space, toggle_watch
from summary import make_pdf, sentences
from words import WORDS

st.set_page_config(page_title="Fund performance", layout="wide")
fund, funds = pick_fund()
code = int(fund["code"])
index = index_for(fund, funds)
group = rivals(fund, funds)

st.info("\n\n".join(sentences(fund, funds)))
one, two, _ = st.columns([1, 1, 2])
watched = fund["key"] in space()["watch"]
one.button("★ On your watchlist" if watched else "☆ Add to watchlist", on_click=toggle_watch, args=(fund["key"],),
           width="stretch")

a, b, c, d = st.columns(4)
nav = get_nav((code,))[code].dropna()
a.metric("Latest NAV", f"₹{nav.iloc[-1]:,.2f}", help=f"{WORDS['NAV']} This one is from {nav.index[-1]:%d %b %Y}.")
for column, years in zip((b, c, d), (1, 3, 5)):
    column.metric(f"{years}-year return" + (" (a year)" if years > 1 else ""), percent(fund[f"return_{years}y"]),
                  help=WORDS["Return a year"] if years > 1 else None)
try:
    pdf = make_pdf(fund, funds, nav, *judge(fund, funds))
    two.download_button("Download one-page PDF", pdf, f"{fund['fund']}.pdf", "application/pdf", width="stretch")
except ImportError:
    two.caption("To download PDFs, install fpdf2.")

left, right = st.columns(2)
period = left.radio("Period", ["1 year", "3 years", "5 years"], index=2, horizontal=True)
view = right.radio("Show", ["NAV", "Growth of ₹10,000"], horizontal=True)
start = nav.index[-1] - pd.DateOffset(years=int(period[0]))
shown = nav.loc[start:]
if len(shown) < 2:
    st.info("Not enough NAVs for this period.")
    st.stop()

if view == "NAV":
    show(lines(shown.to_frame("NAV"), ",.2f", prefix="₹"), f"NAV over {period}", height=420)
else:
    table = (shown / shown.iloc[0] * 10_000).to_frame("This fund")
    codes = [int(x) for x in group["code"] if x != code]
    extra = get_nav(tuple(sorted(set(codes + ([int(index["code"])] if index is not None else [])))))
    extra = extra.reindex(table.index)
    grown = extra / extra.iloc[0] * 10_000
    if index is not None:
        table[index["fund"]] = grown[int(index["code"])]
    full = grown[[x for x in codes if x in grown]].dropna(axis=1, thresh=int(len(grown) * 0.98))
    if full.shape[1] >= 5:
        if index is None:
            table[" "] = float("nan")
        table[f"Typical {fund['kind']} fund"] = full.median(axis=1)
    fig = lines(table, ",.0f", prefix="₹")
    fig.for_each_trace(lambda t: t.update(showlegend=t.name.strip() != "", visible=t.name.strip() != ""))
    show(fig, f"₹10,000 became ₹{table['This fund'].iloc[-1]:,.0f}",
         "The typical fund leaves out funds that closed.", height=420, legend=True)

fall = (shown / shown.cummax() - 1) * 100
show(area(fall), f"Its worst fall was {fall.min():.1f}%",
     "How far it was below its previous best.", height=260)

years = year_columns(funds)
table = pd.DataFrame({"This fund": fund[years].astype(float) * 100,
                      f"Typical {fund['kind']} fund": group[years].median() * 100}).dropna(subset=["This fund"])
table.index = [y.removeprefix("year_") for y in table.index]
if len(table):
    beat = int((table.iloc[:, 0] > table.iloc[:, 1]).sum())
    show(pairs(table), f"It beat the typical fund in {beat} of {len(table)} full years", legend=True)
