import re
from pathlib import Path

import pandas as pd
import streamlit as st

from words import explain_sidebar

DATA = Path(__file__).parent / "data"


@st.cache_data
def load_funds():
    return pd.read_parquet(DATA / "funds.parquet")


@st.cache_data(max_entries=200)
def get_nav(codes):
    """Daily NAVs: one column for each fund code."""
    parts = [pd.read_parquet(file, filters=[("code", "in", list(codes))]) for file in sorted(DATA.glob("nav_*.parquet"))]
    table = pd.concat(parts).pivot(index="date", columns="code", values="nav").sort_index()
    return table[table.index.dayofweek < 5].ffill(limit=7)


def remember_plan():
    st.session_state["plan"] = st.session_state["plan_box"]


def choose(key):
    """Open a fund and clear the search box."""
    st.session_state["fund"] = key
    st.session_state["search_box"] = ""


def search(names, text):
    """Funds whose name or company contains every word typed, in any order."""
    words = [re.sub(r"[^a-z0-9]", "", word) for word in text.lower().split()]
    words = [word for word in words if word]
    if not words:
        return names.iloc[:0]
    found = names[[all(word in key for word in words) for key in names.index]]
    starts = ~found["fund"].str.lower().str.startswith(text.lower().strip())
    return found.assign(closed=~found["active"], later=starts, size=found["fund"].str.len()).sort_values(
        ["closed", "later", "size", "fund"])


def names_table(funds):
    """One row for each fund, whichever plan is still running."""
    return funds.sort_values("active").drop_duplicates("key", keep="last").set_index("key")


def one_plan(funds, key, plan):
    """The chosen plan of a fund, or its other plan if that is all there is."""
    rows = funds[funds["key"] == key].set_index("plan")
    plan = plan if plan in rows.index else rows.index[0]
    fund = rows.loc[plan].copy()
    fund["plan"] = plan
    return fund


def setup():
    """Load the data and draw the sidebar. Every page starts here."""
    if not (DATA / "funds.parquet").exists():
        st.error("The data is not ready. Run prepare.py first.")
        st.stop()
    funds = load_funds()
    if "copy_of" not in funds:
        st.error("The data was made by an older version. Run prepare.py again.")
        st.stop()
    st.session_state.setdefault("plan", "Direct")
    st.session_state["plan_box"] = st.session_state["plan"]
    st.sidebar.radio("Plan", ["Direct", "Regular"], key="plan_box", horizontal=True, on_change=remember_plan,
                     help="Direct is bought from the fund house. Regular is sold by an agent and costs more.")
    st.sidebar.caption(f"{funds['key'].nunique():,} funds. NAVs up to {funds['end'].iloc[0]:%d %b %Y}, from AMFI.")
    explain_sidebar()
    return funds


def add_fund(key, state, box, limit):
    chosen = st.session_state.setdefault(state, [])
    if key not in chosen and len(chosen) < limit:
        chosen.append(key)
    st.session_state[box] = ""


def drop_fund(key, state):
    st.session_state[state].remove(key)


def pick_many(funds, state, limit=4):
    """Search and collect several funds. Returns their rows."""
    names, box = names_table(funds), f"{state}_box"
    chosen = st.session_state.setdefault(state, [st.session_state["fund"]] if st.session_state.get("fund") else [])
    chosen[:] = [key for key in chosen if key in names.index]
    if len(chosen) < limit:
        text = st.text_input(f"Add a fund ({len(chosen)} of {limit} chosen)", key=box, icon=":material/search:",
                             placeholder="Type part of a name, then press Enter")
        if text.strip():
            found = search(names, text)
            found = found[~found.index.isin(chosen)]
            if found.empty:
                st.info("No other fund matches that.")
            for key, row in found.head(6).iterrows():
                st.button(f"Add {row['fund']} · {row['kind']}" + ("" if row["active"] else " · closed"),
                          key=f"{state}-add-{key}", on_click=add_fund, args=(key, state, box, limit), width="stretch")
    for key in chosen:
        st.button(f"✕  {names.at[key, 'fund']}", key=f"{state}-drop-{key}", on_click=drop_fund, args=(key, state),
                  type="tertiary", help="Remove")
    return [one_plan(funds, key, st.session_state["plan"]) for key in chosen]


def market_fund(funds):
    """A plain Nifty 50 index fund, used to stand for the market."""
    found = funds[(funds["plan"] == "Direct") & funds["active"] & funds["fund"].str.contains(r"nifty ?50\b", case=False)
                  & ~funds["fund"].str.contains("value|equal|next|etf|500|arbitrage", case=False)
                  & funds["kind"].str.contains("index", case=False)]
    return None if found.empty else found.sort_values("days").iloc[-1]


def pick_fund():
    """Search box shared by every page. Returns the chosen fund's row and the whole table."""
    funds = setup()
    names = names_table(funds)
    text = st.text_input("Search for a fund", key="search_box", icon=":material/search:",
                         placeholder="Type part of a name, such as hdfc small cap, then press Enter")
    if text.strip():
        found = search(names, text)
        if found.empty:
            st.info("No fund matches that. Try fewer words, or just the company's name.")
        else:
            more = ". Showing the first 10" if len(found) > 10 else ""
            st.caption(f"{len(found):,} match{'es' if len(found) != 1 else ''}{more}")
            for key, row in found.head(10).iterrows():
                label = f"{row['fund']} · {row['kind']}" + ("" if row["active"] else " · closed")
                st.button(label, key=f"pick-{key}", on_click=choose, args=(key,), width="stretch")
        st.stop()
    key = st.session_state.get("fund")
    if key not in names.index:
        st.title("Which fund do you want to look at?")
        st.stop()
    fund = one_plan(funds, key, st.session_state["plan"])
    if fund["plan"] != st.session_state["plan"]:
        st.sidebar.info(f"This fund only has a {fund['plan']} plan.")
    plan = fund["plan"]
    st.title(fund["fund"])
    st.write(f"{fund['company']} · {fund['group']} · **{fund['kind']}** · {plan} plan")
    if not fund["active"]:
        st.warning(f"This fund stopped reporting on {fund['last_nav']:%d %b %Y}. It was probably merged or closed.")
    if fund["doubtful"]:
        st.warning("This fund's NAV jumped oddly, so it is left out of returns and rankings.")
    return fund, funds


def rivals(fund, funds):
    """Running funds of the same kind and plan, including this one."""
    return funds[(funds["kind"] == fund["kind"]) & (funds["group"] == fund["group"])
                 & (funds["plan"] == fund["plan"]) & funds["active"]]


def index_for(fund, funds):
    """The index fund this one is compared with, or None."""
    if pd.isna(fund["index_code"]) or fund["index_code"] == fund["code"]:
        return None
    return funds[funds["code"] == int(fund["index_code"])].iloc[0]


def copies_index(fund):
    return bool(re.search(r"index|etf|exchange traded", fund["kind"], re.I))


def other_plan(fund, funds):
    found = funds[(funds["key"] == fund["key"]) & (funds["plan"] != fund["plan"])]
    return found.iloc[0] if len(found) else None


def year_columns(funds):
    return [c for c in funds if c.startswith("year_")]


def percent(value, sign=False):
    return "–" if pd.isna(value) else f"{value:+.1%}" if sign else f"{value:.1%}"
