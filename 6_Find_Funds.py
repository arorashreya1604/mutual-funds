import pandas as pd
import streamlit as st

from funds import copies_index, setup, year_columns

st.set_page_config(page_title="Find funds", layout="wide")
st.title("Find funds")
funds = setup()
plan = st.session_state["plan"]
running = funds[(funds["plan"] == plan) & funds["active"] & ~funds["doubtful"]]
names = funds.drop_duplicates("code").set_index("code")["fund"]
finder, copycats, houses, graveyard = st.tabs(["Fund finder", "Copycats", "Fund houses", "The graveyard"])
PERCENT = st.column_config.NumberColumn(format="%.1f%%")


def open_from(table, keys, name):
    """Show a table where clicking a row opens that fund."""
    event = st.dataframe(table, hide_index=True, on_select="rerun", selection_mode="single-row", key=name,
                         column_config={c: PERCENT for c in table if table[c].dtype.kind == "f"}
                         | {"Fund": st.column_config.TextColumn(width="large")})
    if event.selection.rows:
        st.session_state["fund"] = keys[event.selection.rows[0]]
        st.switch_page("Home.py")


with finder:
    a, b, c = st.columns(3)
    groups = sorted(running["group"].unique())
    group = a.radio("Broad type", groups, index=groups.index("Equity") if "Equity" in groups else 0)
    kinds = sorted(running.loc[running["group"] == group, "kind"].unique())
    kind = b.pills("Type", kinds, default=kinds[0], key=f"kind-{group}") or kinds[0]
    history = c.radio("History of at least", ["1 year", "3 years", "5 years"], index=1)
    calm = c.checkbox("Calmer than most of its type")
    beat = c.checkbox("Beat an index fund over 3 years")
    found = running[(running["group"] == group) & (running["kind"] == kind)
                    & running[f"return_{history[0]}y"].notna()].copy()
    years = year_columns(funds)
    typical = found[years].median()
    found["Ahead of typical"] = [f"{int((row > typical).sum())} of {int(row.notna().sum())} years"
                                 for _, row in found[years].iterrows()]
    found["share"] = (found[years] > typical).sum(axis=1) / found[years].notna().sum(axis=1)
    if calm:
        found = found[found["risk_3y"] < found["risk_3y"].median()]
    if beat:
        index = funds.set_index("code")["return_3y"]
        found = found[found["return_3y"] > found["index_code"].map(index)]
    found = found.sort_values(["share", "return_3y"], ascending=False)
    st.write(f"**{len(found)} funds.** Steadiest first. Click a row to open it.")
    table = pd.DataFrame({"Fund": found["fund"], "Ahead of typical": found["Ahead of typical"]}
                         | {f"{y}-year return": found[f"return_{y}y"] * 100 for y in (1, 3, 5)}
                         | {"Ups and downs": found["risk_3y"] * 100, "Worst fall": found["worst_fall_3y"] * 100})
    open_from(table, list(found["key"]), f"finder-{kind}-{history}-{calm}-{beat}-{plan}")

with copycats:
    st.write("Active share funds that move almost exactly like an index fund.")
    limit = st.slider("Show matches above (%)", 90, 99, 97) / 100
    active = funds[(funds["plan"] == "Direct") & (funds["copy_match"] >= limit)].sort_values("copy_match", ascending=False)
    if active.empty:
        st.info("No fund matches an index fund that closely. Try a lower number.")
    else:
        index = funds.set_index("code")
        regular = funds[funds["plan"] == "Regular"].drop_duplicates("key").set_index("key")["return_3y"]
        table = pd.DataFrame({
            "Fund": active["fund"], "Type": active["kind"], "Moves like": active["copy_of"].map(names),
            "Match": active["copy_match"] * 100, "Its 3-year return": active["return_3y"] * 100,
            "Regular plan's": active["key"].map(regular) * 100,
            "Index fund's": active["copy_of"].map(index["return_3y"]) * 100})
        st.write(f"**{len(active)} funds.** Click a row to open it.")
        open_from(table, list(active["key"]), f"copy-{limit}")
        st.caption("From two years of weekly NAV changes. A reason to look closer, not proof.")

with houses:
    shares = funds[(funds["plan"] == "Direct") & funds["active"] & ~funds["doubtful"]
                   & funds["group"].str.contains("equity", case=False)].dropna(subset=["return_3y"]).copy()
    shares = shares[~shares.apply(copies_index, axis=1)]
    shares["won"] = shares["return_3y"] > shares.groupby("kind")["return_3y"].transform("median")
    shares["index"] = shares["index_code"].map(funds.set_index("code")["return_3y"])
    shares["beat"] = (shares["return_3y"] > shares["index"]).where(shares["index"].notna())
    alive = funds.groupby("key")["active"].transform("any")
    closed = funds[~alive].drop_duplicates("key").groupby("company").size()
    table = shares.groupby("company").agg(funds=("won", "size"), won=("won", "mean"), beat=("beat", "mean"))
    table = table[table["funds"] >= 4].sort_values("won", ascending=False)
    if table.empty:
        st.info("No fund house has four or more active share funds with three years of history.")
    else:
        st.write("Active share funds over three years, for companies with at least four.")
        st.dataframe(pd.DataFrame({
            "Fund house": table.index, "Share funds": table["funds"],
            "Beat similar funds": table["won"].astype(float) * 100, "Beat an index fund": table["beat"].astype(float) * 100,
            "Funds closed or merged": closed.reindex(table.index).fillna(0).astype(int)}), hide_index=True,
            column_config={"Beat similar funds": PERCENT, "Beat an index fund": PERCENT})
        st.caption("Direct plans only. A few funds can swing these numbers.")

with graveyard:
    alive = funds.groupby("key")["active"].transform("any")
    dead = funds[~alive].sort_values("plan").drop_duplicates("key").sort_values("last_nav", ascending=False)
    st.write(f"**{len(dead):,} funds stopped reporting** during this data.")
    known = dead.dropna(subset=["final_return", "final_typical"])
    if len(known) >= 5:
        behind = (known["final_return"] < known["final_typical"]).mean()
        st.metric("Were behind similar funds in their last year", f"{behind:.0%}", help="About half would be expected by chance")
    st.dataframe(pd.DataFrame({
        "Fund": dead["fund"], "Type": dead["kind"], "Last NAV": dead["last_nav"].dt.date,
        "Its last year": dead["final_return"] * 100, "Similar funds that year": dead["final_typical"] * 100}),
        hide_index=True, column_config={"Fund": st.column_config.TextColumn(width="large"),
                                        "Last NAV": st.column_config.DateColumn(format="DD MMM YYYY"),
                                        "Its last year": PERCENT, "Similar funds that year": PERCENT})
    st.caption("Closed or merged. A few may only have changed their AMFI code.")
