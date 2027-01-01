"""Three plain sentences about a fund, and a one-page PDF."""
import pandas as pd

from funds import index_for, percent, rivals
from rules import find_rule


def sentences(fund, funds):
    holds, warning = find_rule(fund["kind"])
    group = rivals(fund, funds)
    years = next((y for y in (5, 3, 1) if pd.notna(fund[f"return_{y}y"])), None)
    first = f"This is a {fund['kind']} fund. {holds}"
    if years is None:
        return [first, "It does not have a full year of usable results yet.", warning]
    span = "the past year" if years == 1 else f"a year over {years} years"
    column = f"return_{years}y"
    typical = group[column].median()
    word = "more than" if fund[column] > typical + 0.002 else "less than" if fund[column] < typical - 0.002 else "about the same as"
    second = f"It earned {percent(fund[column])} {span}, {word} the typical similar fund ({percent(typical)})"
    index = index_for(fund, funds)
    if index is not None and pd.notna(index[column]):
        second += f", and {'more' if fund[column] > index[column] else 'less'} than an index fund ({percent(index[column])})"
    third = f"At its worst in the last three years it fell {percent(abs(fund['worst_fall_3y']))}. " \
        if pd.notna(fund["worst_fall_3y"]) else ""
    return [first, second + ".", third + warning]


def make_pdf(fund, funds, nav, checks, verdict, reason):
    from fpdf import FPDF

    clean = lambda text: str(text).replace("₹", "Rs ").replace("–", "-").replace("’", "'").encode(
        "latin-1", "replace").decode("latin-1")
    pdf = FPDF()
    pdf.set_margins(18, 16)
    pdf.add_page()

    def write(text, size=10.5, bold=False, gap=2):
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.multi_cell(0, size * 0.48, clean(text), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(gap)

    write(fund["fund"], 18, True, 1)
    write(f"{fund['company']} | {fund['kind']} | {fund['plan']} plan | NAV Rs {nav.iloc[-1]:,.2f} on {nav.index[-1]:%d %b %Y}")
    for line in sentences(fund, funds):
        write(line, gap=1)
    pdf.ln(2)
    write("NAV over time", 12, True, 1)
    top, height, width = pdf.get_y(), 48, 174
    weekly = nav.resample("W").last().dropna()
    low, high = weekly.min(), weekly.max()
    spread = (high - low) or 1
    points = [(18 + width * i / max(len(weekly) - 1, 1), top + height * (1 - (v - low) / spread))
              for i, v in enumerate(weekly)]
    pdf.set_draw_color(123, 47, 190)
    pdf.set_line_width(0.4)
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        pdf.line(x1, y1, x2, y2)
    pdf.set_y(top + height + 2)
    write(f"{weekly.index[0]:%b %Y} to {weekly.index[-1]:%b %Y}. Lowest Rs {low:,.2f}, highest Rs {high:,.2f}.", 9, gap=3)
    write("Returns", 12, True, 1)
    write("   ".join(f"{y} year{'s' if y > 1 else ''}: {percent(fund[f'return_{y}y'])}{' a year' if y > 1 else ''}"
                     for y in (1, 3, 5)))
    write(f"Critical view: {verdict}", 12, True, 1)
    write(reason)
    for question, result, detail in checks:
        write(f"[{result}] {question} {detail}", 9.5, gap=0.5)
    pdf.ln(3)
    write("From AMFI NAVs. Past results do not predict future ones. Student research project, not investment advice.", 8.5)
    return bytes(pdf.output())
