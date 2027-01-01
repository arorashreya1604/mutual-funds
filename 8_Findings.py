import pandas as pd
import streamlit as st

from charts import pairs, ranked, shares, show
from funds import copies_index, setup
from judge import staying_power

st.set_page_config(page_title="Findings", layout="wide")
st.title("Are active mutual funds worth paying for?")
funds = setup()
end = funds["end"].iloc[0]
period = st.radio("Period", ["3 years", "5 years"], index=1, horizontal=True)
years = int(period[0])
start, column = end - pd.DateOffset(years=years), f"return_{years}y"
st.write(f"Every open-ended Indian fund in AMFI's records from {start:%b %Y} to {end:%b %Y}, including those that closed.")

st.header("1. How many beat a cheap index fund?")
equity = funds[(funds["plan"] == "Direct") & funds["group"].str.contains("equity", case=False) & ~funds["doubtful"]
               & (funds["first_nav"] <= start + pd.Timedelta(days=10)) & (funds["last_nav"] > start)]
equity = equity[~equity.apply(copies_index, axis=1)]
returns = funds.set_index("code")[column]
index_of = equity.dropna(subset=["index_code"]).groupby("kind")["index_code"].first()
rows, names = {}, funds.drop_duplicates("code").set_index("code")["fund"]
for kind, part in equity.groupby("kind"):
    if len(part) < 5 or kind not in index_of or pd.isna(returns.get(index_of[kind])):
        continue
    target = returns[index_of[kind]]
    alive = part[part["active"] & part[column].notna()]
    won = (alive[column] > target).sum()
    gone = len(part) - part["active"].sum()
    total = len(alive) + gone
    rows[kind] = {"Beat it": won / total * 100, "Lost to it": (len(alive) - won) / total * 100,
                  "Closed or merged": gone / total * 100, "count": total, "won": won}
if rows:
    table = pd.DataFrame(rows).T.sort_values("Beat it")
    beat, total = int(table["won"].sum()), int(table["count"].sum())
    table.index = [f"{kind} ({int(n)})" for kind, n in zip(table.index, table["count"])]
    show(shares(table[["Beat it", "Lost to it", "Closed or merged"]]),
         f"{beat} of {total} active share funds ({beat / total:.0%}) beat their index fund over {period}",
         "Direct plans only.", height=130 + 38 * len(table), legend=True)
    with st.expander("Which index fund was each type compared with?"):
        for kind, code in index_of.items():
            if kind in rows:
                st.write(f"{kind}: {names[int(code)]}")
        st.caption("A broader index fund was used where no close match had enough history. Least fair for sector and theme funds.")
else:
    st.info("Not enough funds with a matching index fund for this period.")

st.header("2. What do Regular plans cost you?")
both = funds[~funds["doubtful"]].pivot_table(index=["key", "group"], columns="plan", values=column).dropna()
if {"Direct", "Regular"} <= set(both.columns) and len(both) >= 10:
    gap = ((both["Direct"] - both["Regular"]) * 100).reset_index(name="gap")
    sizes = gap.groupby("group")["gap"].agg(["median", "size"])
    sizes = sizes[sizes["size"] >= 5]["median"]
    middle = gap["gap"].median()
    loss = 100_000 * (1.1 ** 20 - (1.1 - middle / 100) ** 20)
    show(ranked(sizes, None, " pts"), f"The typical Regular plan earned {middle:.2f} points a year less than its Direct twin",
         f"On ₹1 lakh growing at 10% for 20 years, that gap would cost about ₹{loss:,.0f}.", height=110 + 36 * len(sizes))

st.header("3. Do winners keep winning?")
share = equity.iloc[0].copy() if len(equity) else None
power = None
if share is not None:
    share["kind"] = "-"
    power = staying_power(share, funds)
if power:
    _, again, total = power
    rate = again / total
    word = "barely better than luck" if 0.2 <= rate <= 0.32 else "better than luck" if rate > 0.32 else "worse than luck"
    st.metric("Top-quarter share funds that were top-quarter again the next year", f"{rate:.0%}")
    st.write(f"{again} of {total} winners repeated, which is **{word}**. Luck alone would give about 25%. "
             "With so few years, this is a hint and not proof.")

st.header("4. What happened to the ones that closed?")
alive = funds.groupby("key")["active"].transform("any")
dead = funds[~alive].sort_values("plan").drop_duplicates("key")
known = dead.dropna(subset=["final_return", "final_typical"])
st.write(f"**{len(dead):,} funds disappeared** in this data.")
if len(known) >= 10:
    behind = (known["final_return"] < known["final_typical"]).mean()
    st.write(f"Of the {len(known):,} with a full final year, **{behind:.0%} were behind similar funds** before they went. "
             "About half would be expected by chance.")

st.header("How far to trust this")
st.markdown("""
- It covers one stretch of the market.
- Some index fund matches are rough.
- A fund that changed type may be in the wrong group.
- Tax and exit fees are left out.
""")
