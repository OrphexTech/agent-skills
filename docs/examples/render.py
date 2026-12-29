"""Draw the README example pictures from the packaged fictional CSV files.

Run from the repository root: python3 docs/examples/render.py
The amounts are recalculated here from the packaged CSV: the budget picture from this checkout,
because no release has today's spend yet, and the other two from the named release. Which query is a
candidate and which is protected is the judgment recorded in that skill's worked example.
"""
import csv
import io
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

RELEASE = "v2.1.0"
OUT = Path(__file__).parent


def rows(slug, release=RELEASE):
    path = f"skills/orphex-{slug}/assets/example-input.csv"
    if release:
        text = subprocess.check_output(["git", "show", f"{release}:{path}"], text=True)
    else:
        text = (OUT.parents[1] / path).read_text(encoding="utf-8")
    return list(csv.DictReader(io.StringIO(text)))


def draw(name, title, blocks, footer):
    """One narrow light card, so it stays readable on a phone and in a dark theme."""
    body, y = [], 34

    def line(text, size=15, weight=400, colour="#1f2328", x=20):
        body.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{colour}">{escape(text)}</text>')

    line(title, 17, 700)
    for heading, colour, lines in blocks:
        y += 18
        top = y
        y += 26
        line(heading, 15, 700, colour, 32)
        for text in lines:
            y += 23
            line(text, x=32)
        y += 14
        body.append(f'<rect x="20" y="{top}" width="4" height="{y - top}" fill="{colour}"/>')
    y += 28
    line(footer, 13, colour="#59636e")
    height = y + 18
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="420" height="{height}" viewBox="0 0 420 {height}" '
        'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif">\n'
        f'<rect x="0.5" y="0.5" width="419" height="{height - 1}" rx="8" fill="#ffffff" stroke="#d1d9e0"/>\n'
        + "\n".join(body) + "\n</svg>\n",
        encoding="utf-8",
    )


def budget():
    row = rows("budget-pacing-forecast", release=None)[0]
    total, spent = float(row["period_budget"]), float(row["spent"])
    days = int(row["period_days"]) - int(row["elapsed_days"])
    today = float(row["spent_today"])
    low, high = (spent + days * float(row[key]) for key in ("future_daily_min", "future_daily_max"))
    draw("budget-pacing", f"USD {total:,.0f} for September, 12 days complete", [
        ("Live balance today, so far", "#1a7f37", [
            f"Spent today: USD {today:,.0f}",
            f"Balance now: USD {total - spent - today:,.0f}",
        ]),
        ("Daily target, set at the end of day 12", "#0969da", [
            f"Spent: USD {spent:,.0f}",
            f"Left: USD {total - spent:,.0f} over {days} days, today included",
            f"Daily target: USD {(total - spent) / days:,.0f}",
        ]),
        ("If future days spend USD 800 to 1,200", "#59636e", [
            f"Period ends at USD {low:,.0f} to {high:,.0f}",
        ]),
    ], "Fictional data. A scenario range, not a promise.")


def negatives():
    data = rows("search-term-cleaning")

    def facts(number):
        row = data[number - 1]
        return [
            f"“{row['query']}”",
            f"CSV data row {number}, {row['campaign_id']}/{row['ad_group_id']}",
            f"USD {float(row['spend']):,.0f} spent, {row['clicks']} clicks, {row['conversions']} demos",
        ]

    draw("negative-candidates", "One candidate, one query to keep", [
        ("Negative candidate: exact, this ad group", "#9a6700", facts(1)),
        ("Protected: do not exclude", "#1a7f37", facts(2)),
    ], "Fictional data. Past spend is not a saving.")


def contribution():
    row = rows("product-profitability-review")[1]
    value = {key: float(row[key]) for key in row if key not in ("product_id", "currency")}
    net = value["gross_revenue"] - value["discounts"] - value["refunds"]
    before = net - value["cost_of_goods"] - value["fulfilment"] - value["payment_fees"]
    ads = value["ad_spend"]
    draw("product-contribution", f"{row['product_id']} (CSV data row 2)", [
        ("Looks healthy", "#59636e", [f"Gross ROAS: {value['gross_revenue'] / ads:.2f}"]),
        ("After returns and costs", "#cf222e", [
            f"Net ROAS: {net / ads:.2f} (break-even {net / before:.2f})",
            f"Contribution after ads: −USD {abs(before - ads):,.0f}",
        ]),
    ], "Fictional data. Contribution, not net profit.")


if __name__ == "__main__":
    budget()
    negatives()
    contribution()
