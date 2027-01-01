"""What each kind of fund must hold under SEBI's rules of 26 February 2026."""
import re

RULES = [
    ("large (&|and) mid", "At least 35% in large companies and 35% in mid-sized ones.",
     "Part of it falls harder than a large cap fund in a crash."),
    ("large cap", "At least 80% in the 100 biggest listed companies.",
     "It holds much the same shares as an index fund, so its fee is hard to earn back."),
    ("mid cap", "At least 65% in mid-sized companies, ranked 101st to 250th by size.",
     "Mid-sized shares can fall much harder than the market and take years to recover."),
    ("small cap", "At least 65% in small companies, ranked 251st or lower by size.",
     "Small shares are hard to sell in a crash, so falls can be deep and long."),
    ("multi cap", "At least 25% each in large, mid-sized and small companies.",
     "At least half must stay in mid and small companies, even when they look expensive."),
    ("flexi cap", "At least 65% in shares of any size. The manager chooses the mix.",
     "You are betting on the manager's judgement, because the rules barely limit the choice."),
    ("focused", "At least 80% in shares, and no more than 30 companies.",
     "With few holdings, one or two bad picks hurt a lot."),
    ("dividend yield", "At least 80% in shares, mainly ones that pay high dividends.",
     "High dividends can be a sign of a business with little room to grow."),
    ("value", "At least 80% in shares, chosen because they look cheap.",
     "Cheap shares can stay cheap for years."),
    ("contra", "At least 80% in shares, chosen by going against popular opinion.",
     "Going against the crowd is often simply wrong, or right too early."),
    ("elss", "At least 80% in shares. It is the tax-saving type, with a three-year lock-in.",
     "You cannot sell for three years. The tax benefit also depends on your tax regime."),
    ("sectoral debt", "At least 80% in highly rated bonds from one sector.",
     "All the lending is tied to one part of the economy."),
    ("sectoral|thematic", "At least 80% in one sector or theme.",
     "These are often launched after the theme has already done well. Funds here are very different from each "
     "other, so comparing them says little."),
    ("conservative", "10% to 25% in shares and the rest in bonds.", "It can still lose money in a bad year."),
    ("balanced hybrid", "40% to 60% in shares and the rest in bonds.", "Around half of it can fall with the market."),
    ("aggressive", "65% to 80% in shares and the rest in bonds.",
     "It behaves mostly like a share fund, despite the word hybrid."),
    ("dynamic asset|balanced advantage", "The manager moves between shares and bonds, with no fixed split.",
     "It relies on timing the market, which few managers do well for long."),
    ("multi asset", "At least three types of asset, with 10% or more in each.",
     "Results depend on when it buys gold, bonds and shares."),
    ("arbitrage", "At least 65% in shares, with the price risk cancelled out using futures.",
     "Treat it as a place to park cash, not to grow wealth."),
    ("equity savings", "At least 65% in shares including hedged ones, with 15% to 40% truly exposed.",
     "Low risk also means low growth."),
    ("overnight", "Loans that are repaid the next day.", "Very safe, but it may not beat inflation."),
    ("liquid", "Loans repaid within 91 days.", "Meant for spare cash, not for growing wealth."),
    ("ultra short duration|ultra short term", "Bonds with an average life of three to six months.",
     "Small losses are possible if a borrower fails."),
    ("low duration|ultra short to short", "Bonds with an average life of six to twelve months.",
     "Small losses are possible if a borrower fails."),
    ("money market", "Loans repaid within one year.", "Low risk and low return."),
    ("medium to long", "Bonds with an average life of four to seven years.",
     "The NAV falls when interest rates rise."),
    ("medium", "Bonds with an average life of three to four years.", "The NAV falls when interest rates rise."),
    ("short", "Bonds with an average life of one to three years.", "The NAV dips when interest rates rise."),
    ("long duration|long term", "Bonds with an average life above seven years.",
     "It swings a lot when interest rates move, even though it holds bonds."),
    ("dynamic", "Bonds of any length. The manager decides based on interest rates.",
     "It relies on guessing where interest rates are going."),
    ("corporate bond", "At least 80% in company bonds rated AA+ or higher.", "Good ratings can still be cut suddenly."),
    ("credit risk", "At least 65% in company bonds rated AA or lower.",
     "It earns more by lending to weaker companies. If one fails, the NAV can drop in a day."),
    ("banking", "At least 80% in bonds from banks and public sector bodies.", "The NAV falls when interest rates rise."),
    ("gilt", "At least 80% in government bonds.",
     "The government is unlikely to default, but the NAV still falls when interest rates rise."),
    ("float", "At least 65% in bonds whose interest rate moves with the market.", "Returns fall when rates fall."),
    ("fund of funds|fof", "At least 95% in other funds.",
     "You may pay two sets of fees: this fund's, and those of the funds inside it."),
    ("gold|silver", "It follows the price of gold or silver.", "Metals earn nothing, so returns depend only on price."),
    ("index|etf|exchange traded", "At least 95% in the shares or bonds of the index it copies.",
     "It falls as much as its index, and never beats it after costs."),
    ("life cycle", "A mix that shifts away from shares as its end year approaches.",
     "This type only began in 2026, so there is little history."),
    ("retirement|child|solution", "A mix of shares and bonds aimed at one goal.",
     "SEBI ended this type in February 2026, so it may be merged into another fund."),
]


def find_rule(kind):
    for pattern, holds, warning in RULES:
        if re.search(pattern, kind.lower()):
            return holds, warning
    return "SEBI's rule for this type is not in this app. Check the fund's own document.", \
        "Make sure you know what it holds before comparing it with anything."


# Index each equity type is fairly compared with, best match first.
INDEXES = [
    ("large (&|and) mid", ["large ?midcap 250", "nifty 100", "nifty 50"]),
    ("large cap", ["nifty 100", "nifty 50"]),
    ("mid cap", ["midcap 150", "nifty 50"]),
    ("small cap", ["small ?cap 250", "nifty 50"]),
    (".*", ["nifty 500", "nifty 50"]),
]
NOT_PLAIN = (r"momentum|quality|equal|low vol|alpha|value|next|shariah|esg|multi ?cap|multi ?factor|top \d|bank|"
             r"\bit\b|pharma|health|auto|infra|arbitrage|dividend|digital|manufactur|consum|realty|etf|enhanced|cap weight")


def index_patterns(kind):
    return next(patterns for pattern, patterns in INDEXES if re.search(pattern, kind.lower()))
