from datetime import date

import pandas as pd
import streamlit as st

from funds import get_nav, market_fund, names_table, one_plan, pick_many, setup
from money import likeness, xirr
from my_space import ON_LAPTOP, remove, save, space, toggle_watch

st.set_page_config(page_title="My space", layout="wide")
st.title("My space")
funds = setup()
names, mine, plan = names_table(funds), space(), st.session_state["plan"]
if ON_LAPTOP:
    st.caption("Saved only on this computer.")
else:
    st.warning("Nothing here is saved on the public site. It disappears when you close the page.")
watch_tab, money_tab, diary_tab = st.tabs(["Watchlist", "My portfolio", "Decision diary"])


def open_fund(key):
    st.session_state["fund"] = key


with watch_tab:
    watched = [key for key in mine["watch"] if key in names.index]
    if not watched:
        st.info("Nothing here yet. Open a fund on the Home page and press Add to watchlist.")
    for key in watched:
        fund = one_plan(funds, key, plan)
        a, b, c, d, e = st.columns([4, 1.3, 1.3, 1.3, 0.6], vertical_alignment="center")
        if a.button(fund["fund"], key=f"open-{key}", width="stretch"):
            open_fund(key)
            st.switch_page("Home.py")
        for column, years in zip((b, c, d), (1, 3, 5)):
            value = fund[f"return_{years}y"]
            column.metric(f"{years} year{'s' if years > 1 else ''}", "–" if pd.isna(value) else f"{value:.1%}")
        e.button("✕", key=f"unwatch-{key}", on_click=toggle_watch, args=(key,), help="Remove")

with money_tab:
    with st.expander("Add something you own", expanded=not mine["holdings"]):
        picked = pick_many(funds, "buying", limit=1)
        if picked:
            fund = picked[0]
            nav = get_nav((int(fund["code"]),))[int(fund["code"])].dropna()
            a, b = st.columns(2)
            amount = a.number_input("Amount invested (₹)", 100, 1_000_000_000, 10_000, 500)
            when = b.date_input("Date", nav.index[0].date(), nav.index[0].date(), nav.index[-1].date(), format="DD/MM/YYYY")
            st.caption(f"{fund['plan']} plan. Add each SIP payment separately.")
            if st.button("Add to my portfolio", type="primary"):
                mine["holdings"].append({"key": fund["key"], "plan": fund["plan"], "amount": amount, "date": str(when)})
                save()
                st.session_state["buying"] = []
                st.rerun()
    rows, flows, latest = [], [], None
    for position, item in enumerate(mine["holdings"]):
        if item["key"] not in names.index:
            continue
        fund = one_plan(funds, item["key"], item["plan"])
        nav = get_nav((int(fund["code"]),))[int(fund["code"])].dropna()
        later = nav.loc[pd.Timestamp(item["date"]):]
        if later.empty:
            continue
        value = item["amount"] / later.iloc[0] * nav.iloc[-1]
        flows.append((later.index[0], -item["amount"]))
        latest = nav.index[-1] if latest is None else max(latest, nav.index[-1])
        rows.append({"position": position, "fund": fund, "paid": item["amount"], "value": value, "date": later.index[0]})
    if rows:
        paid, value = sum(r["paid"] for r in rows), sum(r["value"] for r in rows)
        rate = xirr(flows + [(latest, value)])
        a, b, c = st.columns(3)
        a.metric("You put in", f"₹{paid:,.0f}")
        b.metric("Worth now", f"₹{value:,.0f}", f"{value - paid:+,.0f}")
        c.metric("Yearly return (XIRR)", "–" if rate is None else f"{rate:.1%}")
        for r in rows:
            a, b, c, d = st.columns([5, 2, 2, 0.6], vertical_alignment="center")
            a.write(f"**{r['fund']['fund']}**  \n{r['fund']['kind']} · {r['fund']['plan']} · bought {r['date']:%d %b %Y}")
            b.metric("Put in", f"₹{r['paid']:,.0f}")
            c.metric("Now", f"₹{r['value']:,.0f}", f"{r['value'] / r['paid'] - 1:+.1%}")
            d.button("✕", key=f"sell-{r['position']}", on_click=remove, args=("holdings", r["position"]), help="Remove")
        st.subheader("Where your money is")
        split = pd.DataFrame([{"Type": f"{r['fund']['group']} · {r['fund']['kind']}", "value": r["value"]} for r in rows])
        for kind, part in (split.groupby("Type")["value"].sum() / value).sort_values(ascending=False).items():
            st.progress(float(part), text=f"{kind}: {part:.0%}")
        codes = {int(r["fund"]["code"]): r["fund"]["fund"] for r in rows}
        if len(codes) > 1:
            same = likeness(get_nav(tuple(sorted(codes))))
            close = [(codes[x], codes[y], same.at[x, y]) for i, x in enumerate(same) for y in list(same)[i + 1:]
                     if same.at[x, y] > 0.95]
            for one, two, match in close:
                st.warning(f"{one} and {two} move almost the same way ({match:.0%}). Owning both adds very little.")
        st.caption("Leaves out tax, exit fees, stamp duty and anything you sold.")

with diary_tab:
    picked = pick_many(funds, "noting", limit=1)
    if picked:
        view = st.radio("My view", ["I would invest", "Not sure", "I would avoid it"], horizontal=True)
        note = st.text_area("Why? What would prove me wrong?", max_chars=1000)
        if st.button("Save to diary", type="primary", disabled=not note.strip()):
            mine["diary"].append({"key": picked[0]["key"], "plan": picked[0]["plan"], "view": view, "note": note.strip(),
                                  "date": str(date.today())})
            save()
            st.session_state["noting"] = []
            st.rerun()
    market = market_fund(funds)
    for position, entry in reversed(list(enumerate(mine["diary"]))):
        if entry["key"] not in names.index:
            continue
        fund = one_plan(funds, entry["key"], entry["plan"])
        codes = [int(fund["code"])] + ([int(market["code"])] if market is not None else [])
        prices, day = get_nav(tuple(sorted(set(codes)))), pd.Timestamp(entry["date"])
        with st.container(border=True):
            st.markdown(f"**{fund['fund']}** · {day:%d %b %Y} · {entry['view']}")
            st.text(entry["note"])
            if (prices.index[-1] - day).days < 7:
                st.caption("Too soon to tell.")
            else:
                change = prices.iloc[-1] / prices.loc[:day].ffill().iloc[-1] - 1
                text = f"Since then: {change[codes[0]]:+.1%}"
                if len(codes) > 1:
                    text += f", against {change[codes[1]]:+.1%} for a Nifty 50 index fund"
                st.write(text + ".")
            st.button("Delete", key=f"diary-{position}", on_click=remove, args=("diary", position), type="tertiary")
