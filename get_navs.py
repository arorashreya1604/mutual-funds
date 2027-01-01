"""Download the daily NAV of every Indian mutual fund for the past five years from AMFI.

Run it again at any time: months already saved are skipped and recent ones are updated.
"""
import time
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path

import pandas as pd

YEARS = 5
FOLDER = Path.home() / "mutual-fund-data"
ADDRESS = "https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx?"


def months_needed(today):
    """First and last day of every month in the past five years."""
    months = pd.period_range(f"{today.year - YEARS}-{today.month:02d}", today.strftime("%Y-%m"), freq="M")
    return [(m.start_time.date(), min(m.end_time.date(), today)) for m in months]


def download(start, end):
    """AMFI's text file for all funds between two dates, trying three times."""
    query = urllib.parse.urlencode({"frmdt": f"{start:%d-%b-%Y}", "todt": f"{end:%d-%b-%Y}"})
    request = urllib.request.Request(ADDRESS + query, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=300) as reply:
                return reply.read().decode("utf-8", errors="replace")
        except OSError as error:
            print(f"  attempt {attempt} failed: {error}")
            time.sleep(10 * attempt)
    raise ConnectionError("AMFI did not answer. Run the script again later.")


def read_report(text):
    """Split AMFI's text into a table of NAVs and a table of fund details."""
    columns, category, company, navs, funds = None, "", "", [], {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("Scheme Code;"):
            columns = [c.strip() for c in line.split(";")]
        elif ";" not in line:
            if "Schemes" in line and "(" in line:
                category = line
            else:
                company = line
        elif columns:
            parts = line.split(";")
            if len(parts) != len(columns) or not parts[0].strip().isdigit():
                continue
            row = dict(zip(columns, (p.strip() for p in parts)))
            code = int(row["Scheme Code"])
            navs.append((code, row["Date"], row["Net Asset Value"]))
            if code not in funds:
                funds[code] = {
                    "code": code, "name": row.get("NAV Name") or row.get("Scheme Name", ""),
                    "company": company, "category": category, "plan": row.get("Plan", ""),
                    "option": row.get("Option", ""), "isin": row.get("ISIN Div Payout/ISIN Growth", "")}
    if columns is None:
        raise ValueError("AMFI sent something other than NAV data. Try again later.")
    nav = pd.DataFrame(navs, columns=["code", "date", "nav"])
    nav["date"] = pd.to_datetime(nav["date"], format="%d-%b-%Y", errors="coerce")
    nav["nav"] = pd.to_numeric(nav["nav"].str.replace(",", ""), errors="coerce")
    nav = nav[nav["nav"] > 0].dropna().drop_duplicates(["code", "date"], keep="last")
    return nav.astype({"code": "int32"}), pd.DataFrame(list(funds.values()))


def is_finished(file, end):
    """True if the month was saved at least a week after it ended."""
    if not file.exists():
        return False
    return (datetime.fromtimestamp(file.stat().st_mtime).date() - end).days >= 7


def main():
    nav_folder, fund_folder = FOLDER / "nav", FOLDER / "funds_by_month"
    nav_folder.mkdir(parents=True, exist_ok=True)
    fund_folder.mkdir(exist_ok=True)
    months = months_needed(date.today())
    missing = []
    for number, (start, end) in enumerate(months, start=1):
        label = f"{start:%Y-%m}"
        nav_file, fund_file = nav_folder / f"{label}.parquet", fund_folder / f"{label}.parquet"
        if is_finished(nav_file, end) and fund_file.exists():
            continue
        print(f"[{number}/{len(months)}] {start:%b %Y}", flush=True)
        try:
            nav, funds = read_report(download(start, end))
        except ValueError:
            nav, funds = pd.DataFrame(), pd.DataFrame()
        if nav.empty:
            print("  no NAVs found, skipped")
            missing.append(f"{start:%b %Y}")
            if len(missing) == 3:
                print("Stopping: AMFI sent no NAVs for three months. Try again later.")
                break
            time.sleep(2)
            continue
        funds.to_parquet(fund_file, index=False)
        nav.to_parquet(nav_file, index=False)
        print(f"  {len(nav):,} NAVs from {len(funds):,} funds")
        time.sleep(2)

    files = sorted(fund_folder.glob("*.parquet"))
    if not files:
        print("Nothing was saved.")
        return
    funds = pd.concat([pd.read_parquet(f) for f in files]).drop_duplicates("code", keep="last")
    nav = pd.read_parquet(nav_folder)
    dates = nav.groupby("code")["date"].agg(first_nav="min", last_nav="max", days="size").reset_index()
    funds = funds.merge(dates, on="code").sort_values("name")
    funds.to_parquet(FOLDER / "funds.parquet", index=False)
    funds.to_csv(FOLDER / "funds.csv", index=False, encoding="utf-8-sig")
    print(f"\nDone: {len(nav):,} NAVs from {len(funds):,} funds, "
          f"{nav['date'].min():%d %b %Y} to {nav['date'].max():%d %b %Y}")
    if missing:
        print("Months without data: " + ", ".join(missing))
    print(f"Saved in {FOLDER}")


if __name__ == "__main__":
    main()
