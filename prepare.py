"""Turn the downloaded NAVs into small, clean files for the website. Run this once after get_navs.py."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from names import clean_name, find_plan, is_growth, match_key, split_category
from rules import NOT_PLAIN, index_patterns

YEARS = 5
SOURCE = Path.home() / "mutual-fund-data"
TARGET = Path(__file__).parent / "data"


def load_raw():
    files = sorted((SOURCE / "nav").glob("*.parquet"))
    if not files:
        raise SystemExit(f"No NAV files in {SOURCE}. Run get_navs.py first.")
    last = pd.Period(files[-1].stem, "M")
    wanted = pd.period_range(last - YEARS * 12, last, freq="M")
    have = {f.stem: f for f in files}
    missing = [str(m) for m in wanted[1:] if str(m) not in have]
    if missing:
        print("WARNING: these months are missing, so results will be wrong:", ", ".join(missing))
    nav = pd.concat([pd.read_parquet(have[str(m)]) for m in wanted if str(m) in have], ignore_index=True)
    return nav, pd.read_parquet(SOURCE / "funds.parquet")


def pick_funds(funds, nav):
    """Open-ended funds that keep their profits, one row for each fund and plan."""
    days = nav.groupby("code")["date"].agg(first_nav="min", last_nav="max", days="size")
    funds = funds.drop(columns=["first_nav", "last_nav", "days"], errors="ignore").merge(
        days, left_on="code", right_index=True)
    funds = funds[funds["category"].str.contains("open", case=False)]
    funds = funds[[is_growth(n, o, c) for n, o, c in zip(funds["name"], funds["option"], funds["category"])]].copy()
    funds["plan"] = [find_plan(n, p) for n, p in zip(funds["name"], funds["plan"])]
    funds["fund"] = [clean_name(n) for n in funds["name"]]
    funds[["group", "kind"]] = [split_category(c) for c in funds["category"]]
    funds["key"] = [match_key(f"{c}{f}") for c, f in zip(funds["company"], funds["fund"])]
    funds = funds.sort_values(["last_nav", "days"]).drop_duplicates(["key", "plan"], keep="last")
    # A fund's two plans should carry the same name and type.
    for column in ["fund", "group", "kind"]:
        funds[column] = funds.groupby("key")[column].transform("last")
    return funds.reset_index(drop=True)


def repair_jumps(wide):
    """Undo face-value changes (NAV suddenly 10, 100 or 1,000 times bigger or smaller)."""
    repaired, doubtful = [], []
    for code in wide.columns:
        series = wide[code].dropna()
        ratio = series / series.shift(1)
        for day in ratio.index[(ratio > 1.5) | (ratio < 0.6)]:
            power = np.log10(ratio[day])
            if round(power) != 0 and abs(power - round(power)) < 0.03:
                wide.loc[wide.index < day, code] *= ratio[day]
                repaired.append(code)
            else:
                doubtful.append(code)
    return set(repaired), set(doubtful)


def measure(wide, funds, end):
    """Return, risk and year-by-year results for every fund."""
    daily = wide[wide.index.dayofweek < 5].ffill(limit=7)
    moves = daily.pct_change(fill_method=None)
    table = funds.set_index("code")
    now = daily.loc[:end].iloc[-1]
    for years in (1, 3, 5):
        start = end - pd.DateOffset(years=years)
        past = daily.loc[:start]
        begin = past.iloc[-1] if len(past) else daily.loc[:start + pd.Timedelta(days=5)].iloc[-1]
        table[f"return_{years}y"] = (now / begin) ** (1 / years) - 1
    recent = moves.loc[end - pd.DateOffset(years=3):end]
    enough = recent.count() > 600
    table["risk_3y"] = (recent.std() * 252 ** 0.5).where(enough)
    window = daily.loc[end - pd.DateOffset(years=3):end]
    table["worst_fall_3y"] = (window / window.cummax() - 1).min().where(enough)
    by_year = daily.groupby(daily.index.year).last()
    yearly = by_year / by_year.shift(1) - 1
    for year in yearly.index[1:]:
        table[f"year_{year}"] = yearly.loc[year]
    return table.reset_index()


def choose_index(table):
    """For each kind of share fund, the plain Direct index fund with the longest history."""
    plain = table[(table["plan"] == "Direct") & table["active"]
                  & table["kind"].str.contains("index", case=False)
                  & ~table["fund"].str.contains(NOT_PLAIN, case=False)]
    chosen = {}
    for kind in table.loc[table["group"].str.contains("equity", case=False), "kind"].unique():
        for pattern in index_patterns(kind):
            spaced = plain["fund"].str.replace(r"(?i)nifty\s*(?=\d)", "nifty ", regex=True)
            found = plain[spaced.str.contains(rf"{pattern}\b", case=False) & plain["return_3y"].notna()]
            if pattern == "nifty 50":
                found = found[~found["fund"].str.contains("500", regex=False)]
            if len(found):
                chosen[kind] = int(found.sort_values(["days", "return_3y"]).iloc[-1]["code"])
                break
    return table["kind"].map(chosen).where(table["group"].str.contains("equity", case=False))


def find_copycats(table, wide, end):
    """For each active share fund, the index fund it moves most like over two years."""
    weekly = wide.loc[end - pd.DateOffset(years=2):end].resample("W-FRI").last().pct_change(fill_method=None)
    usable = weekly.columns[weekly.count() > 90]
    direct = table[(table["plan"] == "Direct") & table["active"] & ~table["doubtful"] & table["code"].isin(usable)]
    is_index = direct["kind"].str.contains("index", case=False)
    indexes = direct.loc[is_index, "code"]
    shares = direct.loc[~is_index & direct["group"].str.contains("equity", case=False), "code"]
    table["copy_of"], table["copy_match"] = np.nan, np.nan
    if indexes.empty or shares.empty:
        return
    score = lambda codes: (lambda x: ((x - x.mean()) / x.std(ddof=0)).fillna(0).to_numpy())(weekly[list(codes)])
    match = score(shares).T @ score(indexes) / len(weekly)
    best = match.argmax(axis=1)
    where = table.set_index("code").index.get_indexer(list(shares))
    table.loc[where, "copy_of"] = indexes.to_numpy()[best].astype(float)
    table.loc[where, "copy_match"] = match[np.arange(len(best)), best]


def last_year_of_closed(table, wide):
    """Return in each closed fund's final year, and what similar funds earned over the same days."""
    table["final_return"], table["final_typical"] = np.nan, np.nan
    filled = wide.ffill(limit=7)
    by_kind = {k: list(g["code"]) for k, g in table[~table["doubtful"]].groupby(["group", "kind", "plan"])}
    for row in table[~table["active"] & ~table["doubtful"]].itertuples():
        start = row.last_nav - pd.DateOffset(years=1)
        if row.first_nav > start:
            continue
        before, after = filled.loc[:start], filled.loc[:row.last_nav]
        if before.empty:
            continue
        change = after.iloc[-1][by_kind[(row.group, row.kind, row.plan)]] / before.iloc[-1] - 1
        table.loc[row.Index, "final_return"] = change[row.code]
        table.loc[row.Index, "final_typical"] = change.drop(row.code).median()


def main():
    nav, funds = load_raw()
    funds = pick_funds(funds, nav)
    nav = nav[nav["code"].isin(funds["code"])]
    wide = nav.pivot(index="date", columns="code", values="nav").sort_index()
    repaired, doubtful = repair_jumps(wide)

    weekdays = wide[wide.index.dayofweek < 5]
    reporting = weekdays.notna().sum(axis=1)
    end = reporting.index[reporting > 0.5 * reporting.iloc[-60:].max()][-1]
    table = measure(wide, funds, end)
    table["active"] = table["last_nav"] >= end - pd.Timedelta(days=15)
    table["adjusted"], table["doubtful"] = table["code"].isin(repaired), table["code"].isin(doubtful)
    numbers = [c for c in table if c.startswith(("return_", "risk_", "worst_", "year_"))]
    table.loc[table["doubtful"], numbers] = np.nan
    table["index_code"] = choose_index(table)
    table["end"] = end
    find_copycats(table, wide, end)
    last_year_of_closed(table, wide)

    TARGET.mkdir(exist_ok=True)
    table.drop(columns=["category", "option", "key"]).assign(key=table["key"]).sort_values("fund").to_parquet(
        TARGET / "funds.parquet", index=False)
    clean = wide.rename_axis(columns="code").stack().dropna().rename("nav").reset_index()
    for old in TARGET.glob("nav_*.parquet"):
        old.unlink()
    for year, part in clean.groupby(clean["date"].dt.year):
        part.sort_values(["code", "date"]).astype({"code": "int32"}).to_parquet(
            TARGET / f"nav_{year}.parquet", index=False, row_group_size=50_000)

    print(f"Ready: {table['key'].nunique():,} funds ({table['active'].sum():,} plans still running, "
          f"{(~table['active']).sum():,} closed), up to {end:%d %b %Y}")
    print(f"NAV jumps repaired: {len(repaired)}. Left out of rankings because of odd jumps: {len(doubtful)}")
    print("Index fund used for each type:")
    names = table.set_index("code")["fund"]
    for kind, code in table.dropna(subset="index_code").drop_duplicates("kind").set_index("kind")["index_code"].items():
        print(f"  {kind}: {names[int(code)]}")
    biggest = max(f.stat().st_size for f in TARGET.iterdir()) / 1e6
    print(f"Saved in {TARGET}. Largest file: {biggest:.0f} MB")


if __name__ == "__main__":
    main()
