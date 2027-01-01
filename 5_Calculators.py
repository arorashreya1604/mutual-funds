import pandas as pd
import streamlit as st

from charts import lines, pairs, ranked, show
from funds import get_nav, index_for, market_fund, one_plan, other_plan, percent, pick_fund, rivals
from money import crashes, lump_or_sip, sip, through_crash, timing

st.set_page_config(page_title="Calculators", layout="wide")
fund, funds = pick_fund()
code = int(fund["code"])
nav = get_nav((code,))[code].dropna()
index = index_for(fund, funds)
if fund["doubtful"]:
    st.stop()
sip_tab, lump_tab, timing_tab, fee_tab, crash_tab = st.tabs(
    ["SIP", "All at once or SIP", "Bad timing", "Cost of fees", "Crash test"])

with sip_tab:
    a, b = st.columns(2)
    amount = a.number_input("Amount each month (₹)", 100, 1_000_000, 5_000, 500)
    first, last = nav.index[0].date(), (nav.index[-1] - pd.DateOffset(months=3)).date()
    if last <= first:
        st.info("This fund is too new for a SIP test.")
    else:
        start = b.date_input("Starting", first, first, last, format="DD/MM/YYYY")
        table, rate = sip(nav, amount, start)
        paid, value = table.iloc[-1]
        x, y, z = st.columns(3)
        x.metric("You put in", f"₹{paid:,.0f}")
        y.metric("It became", f"₹{value:,.0f}", f"{value - paid:+,.0f}")
        z.metric("Yearly return (XIRR)", percent(rate) if rate is not None else "–")
        if index is not None:
            other = get_nav((int(index["code"]),))[int(index["code"])].dropna()
            if other.index[0] <= table.index[0] + pd.Timedelta(days=7):
                twin, _ = sip(other, amount, start)
                table["Same SIP in an index fund"] = twin["Value"].reindex(table.index).ffill()
                gap = value - table["Same SIP in an index fund"].iloc[-1]
                st.write(f"The same SIP in **{index['fund']}** would be worth ₹{abs(gap):,.0f} "
                         f"**{'less' if gap > 0 else 'more'}**.")
        order = ["Value"] + [c for c in table if "index" in c] + ["Money put in"]
        show(lines(table[order], ",.0f", prefix="₹"), "Your SIP over time", height=380, legend=True)
        st.caption("Leaves out tax, exit fees and stamp duty.")

with lump_tab:
    total = st.number_input("Total to invest (₹)", 1_200, 100_000_000, 60_000, 1_000)
    table = lump_or_sip(nav, total)
    if len(table) < 6:
        st.info("This needs about a year and a half of NAVs.")
    else:
        won = (table["All at once"] > table["Spread over 12 months"]).mean()
        show(lines(table, ",.0f", prefix="₹"),
             f"Investing at once did better from {won:.0%} of starting months",
             "Each point is the value one year after starting in that month.", legend=True)
        a, b = st.columns(2)
        a.metric("All at once, worst result", f"₹{table['All at once'].min():,.0f}")
        b.metric("Spread out, worst result", f"₹{table['Spread over 12 months'].min():,.0f}")
        st.caption("Money still waiting to be invested earns nothing in this test.")

with timing_tab:
    results, years = timing(nav, 10_000)
    if years < 2:
        st.info("This needs at least two years of NAVs.")
    else:
        worst, normal, best = results.values()
        st.write(f"₹10,000 invested once a year for {years} years, ₹{years * 10_000:,} in total.")
        columns = st.columns(3)
        for column, (name, value) in zip(columns, results.items()):
            column.metric(name, f"₹{value:,.0f}")
        st.write(f"Against investing on the first day, perfect timing added ₹{best - normal:,.0f} "
                 f"and the worst timing cost ₹{normal - worst:,.0f}.")

with fee_tab:
    direct, regular = (one_plan(funds, fund["key"], p) for p in ("Direct", "Regular"))
    years = next((y for y in (5, 3, 1) if pd.notna(direct[f"return_{y}y"]) and pd.notna(regular[f"return_{y}y"])), None)
    if other_plan(fund, funds) is None or years is None:
        st.info("This needs both a Direct and a Regular plan with a year of history.")
    else:
        gap = direct[f"return_{years}y"] - regular[f"return_{years}y"]
        st.write(f"Over {years} year{'s' if years > 1 else ''}, the Direct plan earned **{gap * 100:.2f} points a year more** "
                 "than the Regular plan of this same fund.")
        a, b = st.columns(2)
        amount = a.number_input("Amount invested (₹)", 1_000, 100_000_000, 100_000, 10_000)
        growth = b.slider("If the Direct plan earned this much a year (%)", 1, 15, 10) / 100
        table = pd.DataFrame({
            "Direct": [amount * (1 + growth) ** y for y in (10, 20, 30)],
            "Regular": [amount * (1 + growth - gap) ** y for y in (10, 20, 30)]},
            index=["After 10 years", "After 20 years", "After 30 years"])
        table["You lose"] = table["Direct"] - table["Regular"]
        st.table(table.map(lambda v: f"₹{v:,.0f}"))
        st.caption("Assumes the gap stays the same.")

with crash_tab:
    market = market_fund(funds)
    if market is None:
        st.info("No Nifty 50 index fund was found to measure the market with.")
    else:
        base = get_nav((int(market["code"]),))[int(market["code"])].dropna()
        group = rivals(fund, funds)
        others = get_nav(tuple(sorted(group["code"].astype(int)))).ffill(limit=7)
        bars, rows = {}, []
        for high, low in crashes(base):
            mine, whole = through_crash(nav, high, low), through_crash(base, high, low)
            if mine is None:
                continue
            similar = (others.asof(low) / others.asof(high) - 1).median()
            label = f"{high:%b %Y} to {low:%b %Y}"
            bars[label] = {"This fund": mine[0] * 100, "Nifty 50 index fund": whole[0] * 100}
            days = lambda d: "Not yet" if d is None else f"{d} days"
            rows.append({"Market fall": label, "This fund": percent(mine[0]), "Nifty 50": percent(whole[0]),
                         f"Typical {fund['kind']} fund": percent(similar), "This fund recovered in": days(mine[1]),
                         "Nifty 50 recovered in": days(whole[1])})
        if not rows:
            st.info("This fund was not running during the market's big falls in this data.")
        else:
            held = sum(row["This fund"] > row["Nifty 50 index fund"] for row in bars.values())
            show(pairs(pd.DataFrame(bars).T), f"It held up better than the market in {held} of {len(rows)} big falls",
                 legend=True)
            st.dataframe(pd.DataFrame(rows), hide_index=True)
            st.caption("Recovery is counted from the market's lowest point.")
