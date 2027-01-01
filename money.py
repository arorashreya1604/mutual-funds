"""The sums behind the calculators."""
import pandas as pd


def buy_days(nav, start, end, day=1):
    """First trading day on or after the same day of every month."""
    dates = pd.date_range(pd.Timestamp(start).replace(day=1), end, freq="MS") + pd.Timedelta(days=day - 1)
    spots = nav.index.searchsorted(dates[dates <= nav.index[-1]])
    return nav.index[sorted(set(s for s in spots if s < len(nav)))]


def sip(nav, amount, start):
    """Money put in and its value on every day, and the yearly return."""
    days = buy_days(nav, start, nav.index[-1])
    units = (amount / nav[days]).reindex(nav.index, fill_value=0).cumsum()
    paid = pd.Series(amount, index=days, dtype=float).reindex(nav.index, fill_value=0).cumsum()
    table = pd.DataFrame({"Money put in": paid, "Value": units * nav})[paid > 0]
    flows = [(day, -amount) for day in days] + [(nav.index[-1], table["Value"].iloc[-1])]
    return table, xirr(flows)


def xirr(flows):
    """Yearly return when money moved on different dates. None if there is no sensible answer."""
    first = min(day for day, _ in flows)
    total = lambda rate: sum(money / (1 + rate) ** ((day - first).days / 365.25) for day, money in flows)
    low, high = -0.99, 10.0
    if max(day for day, _ in flows) - first < pd.Timedelta(days=30) or total(low) * total(high) > 0:
        return None
    for _ in range(100):
        middle = (low + high) / 2
        low, high = (middle, high) if total(low) * total(middle) > 0 else (low, middle)
    return middle


def lump_or_sip(nav, amount):
    """Value after a year of investing at once and of spreading it over 12 months, for every start month."""
    days, rows = buy_days(nav, nav.index[0], nav.index[-1]), {}
    for i in range(len(days) - 12):
        last = nav[days[i + 12]]
        rows[days[i]] = {"All at once": amount * last / nav[days[i]],
                         "Spread over 12 months": sum(amount / 12 / nav[d] for d in days[i:i + 12]) * last}
    return pd.DataFrame(rows).T


def timing(nav, amount):
    """Investing once a year on the worst day, the first day and the best day."""
    picks = {"Worst day every year": lambda y: y.idxmax(), "First day every year": lambda y: y.index[0],
             "Best day every year": lambda y: y.idxmin()}
    years = [part for _, part in nav.groupby(nav.index.year) if len(part) > 200]
    return {name: sum(amount / nav[pick(y)] for y in years) * nav.iloc[-1] for name, pick in picks.items()}, len(years)


def crashes(market, count=3):
    """The market's biggest falls as (day of the high, day of the low), without overlaps."""
    fall, found = market / market.cummax() - 1, []
    while len(found) < count and fall.min() < -0.05:
        low = fall.idxmin()
        high = market.loc[:low].idxmax()
        after = market.loc[low:]
        back = after.index[after >= market[high]]
        end = back[0] if len(back) else market.index[-1]
        found.append((high, low))
        fall = fall[(fall.index < high) | (fall.index > end)]
        if fall.empty:
            break
    return sorted(found)


def through_crash(nav, high, low):
    """Change from the market's high to its low, and days needed to get back. None if the fund was not running."""
    if nav.index[0] > high or nav.index[-1] < low:
        return None
    start, bottom = nav.asof(high), nav.asof(low)
    after = nav.loc[low:]
    back = after.index[after >= start]
    return bottom / start - 1, (back[0] - low).days if len(back) else None


def likeness(prices):
    """How closely funds move together, from two years of weekly changes."""
    weekly = prices.loc[prices.index[-1] - pd.DateOffset(years=2):].resample("W-FRI").last().pct_change(fill_method=None)
    return weekly.corr(min_periods=50)
