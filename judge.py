"""Strict checks on one fund. The default answer is no: a fund has to earn its place."""
import pandas as pd

from funds import copies_index, index_for, other_plan, percent, rivals, year_columns

GOOD, CHECK, BAD, UNKNOWN = "Pass", "Weak", "Fail", "No data"


def staying_power(fund, funds):
    """How often a top-quarter fund was in the top quarter again the next year."""
    years = year_columns(funds)
    direct = funds[funds["plan"] == "Direct"]
    for label, pool in [(f"{fund['kind']} funds", direct[direct["kind"] == fund["kind"]]),
                        (f"{fund['group']} funds", direct[direct["group"] == fund["group"]])]:
        again = total = 0
        for first, second in zip(years, years[1:]):
            for _, kind in pool.groupby("kind"):
                both = kind.dropna(subset=[first, second])
                if len(both) < 8:
                    continue
                winners = both[first].rank(pct=True) > 0.75
                total += int(winners.sum())
                again += int((both[second].rank(pct=True) > 0.75)[winners].sum())
        if total >= 20:
            return label, again, total
    return None


def judge(fund, funds):
    """List of (question, result, detail), then a verdict and the reason for it."""
    group, checks = rivals(fund, funds), []
    index, twin = index_for(fund, funds), other_plan(fund, funds)
    add = lambda question, result, detail: checks.append((question, result, detail))
    copies = copies_index(fund)

    if index is not None:
        years = next((y for y in (5, 3, 1) if pd.notna(fund[f"return_{y}y"]) and pd.notna(index[f"return_{y}y"])), None)
        if years:
            gap = fund[f"return_{years}y"] - index[f"return_{years}y"]
            add("Did it beat a cheap index fund?", GOOD if gap >= 0.01 else CHECK if gap > 0 else BAD,
                f"{gap * 100:+.1f} points a year over {years} year{'s' if years > 1 else ''}, against {index['fund']}")
        else:
            add("Did it beat a cheap index fund?", UNKNOWN, "Not enough shared history")

    if not copies:
        known = group["return_3y"].dropna()
        if pd.notna(fund["return_3y"]) and len(known) >= 5:
            beaten = (known < fund["return_3y"]).sum() / max(len(known) - 1, 1)
            add("Did it beat similar funds?", GOOD if beaten >= 0.75 else CHECK if beaten >= 0.5 else BAD,
                f"Better than {beaten:.0%} of {fund['kind']} funds over three years")
        else:
            add("Did it beat similar funds?", UNKNOWN, "Needs three years of history and five similar funds")

        years = year_columns(funds)
        results = pd.DataFrame({"fund": fund[years].astype(float), "typical": group[years].median()}).dropna()
        if len(results) >= 3:
            wins = int((results["fund"] > results["typical"]).sum())
            share = wins / len(results)
            add("Was it steady, or lucky once?", GOOD if share >= 0.75 else CHECK if share >= 0.5 else BAD,
                f"Ahead of the typical fund in {wins} of {len(results)} full years")
        else:
            add("Was it steady, or lucky once?", UNKNOWN, "Fewer than three full years")

        falls = group["worst_fall_3y"].dropna()
        if pd.notna(fund["worst_fall_3y"]) and len(falls) >= 5:
            typical = falls.median()
            extra = fund["worst_fall_3y"] - typical
            edge = max(abs(typical) * 0.1, 0.001)
            add("Did it protect you in a fall?", GOOD if extra > edge else BAD if extra < -edge else CHECK,
                f"Worst fall {percent(fund['worst_fall_3y'])}, against {percent(typical)} for the typical fund")
        else:
            add("Did it protect you in a fall?", UNKNOWN, "Needs three years of history")

        safe = funds.loc[(funds["kind"] == "Liquid") & (funds["plan"] == "Direct"), "return_3y"].median()
        reward = (group["return_3y"] - safe) / group["risk_3y"]
        if pd.notna(fund["risk_3y"]) and pd.notna(safe) and reward.count() >= 5:
            own = (fund["return_3y"] - safe) / fund["risk_3y"]
            beaten = (reward.dropna() < own).sum() / max(reward.count() - 1, 1)
            add("Was the risk worth it?", BAD if own <= 0 else GOOD if beaten >= 0.75 else CHECK if beaten >= 0.5 else BAD,
                "It earned less than a safe liquid fund" if own <= 0 else
                f"Return for each unit of risk was better than {beaten:.0%} of similar funds")
        else:
            add("Was the risk worth it?", UNKNOWN, "Needs three years of history")

    if twin is not None:
        years = next((y for y in (5, 3, 1) if pd.notna(fund[f"return_{y}y"]) and pd.notna(twin[f"return_{y}y"])), None)
        if years:
            gap = abs(twin[f"return_{years}y"] - fund[f"return_{years}y"])
            if fund["plan"] == "Regular":
                add("Are you paying too much?", BAD if gap >= 0.002 else CHECK,
                    f"The Direct plan of this same fund earned {gap * 100:.2f} points a year more")
            else:
                add("Are you paying too much?", GOOD, f"Direct plan: you avoid about {gap * 100:.2f} points a year in commission")

    history = (fund["last_nav"] - fund["first_nav"]).days / 365.25
    add("Is there enough history?", GOOD if history >= 4.9 else CHECK if history >= 3 else BAD,
        f"{history:.1f} years of NAVs in this data")

    results = [result for _, result, _ in checks]
    lost = [q for q, r, _ in checks if r == BAD]
    beat_index = next((r for q, r, _ in checks if "index fund" in q), None)
    if not fund["active"]:
        return checks, "Closed", "It no longer reports a NAV, so there is nothing to buy."
    if fund["doubtful"]:
        return checks, "Cannot be judged", "Its NAV jumped in a way this app cannot explain."
    if copies:
        return checks, "Judge it on cost", "It copies an index, so compare its cost with other funds copying the same one."
    if history < 3:
        return checks, "Too new to judge", "It has fewer than three years of results."
    if len(lost) >= 3 or (beat_index == BAD and len(lost) >= 2):
        return checks, "Hard to justify", "It fails on " + ", ".join(q.rstrip("?").lower() for q in lost) + "."
    if not lost and results.count(GOOD) >= 5:
        return checks, "Worth a closer look", "It passes the checks. Research it further before investing."
    return checks, "Not convincing", "It passes some checks, but not enough to clearly deserve its fee."
