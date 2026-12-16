"""Write practice/own_data/sales_export/: four small files in the shape of a plain B2B sales export, to try the tool
on data that is not its own (start it with: bash start.sh --own).

Synthetic data only: every company, product and person here is made up for this file. The shape is that of the
public "CRM Sales Opportunities" practice data set (Maven Analytics): accounts.csv, products.csv, sales_teams.csv
and sales_pipeline.csv with the same headings, one row for each opportunity, four stage words (Prospecting,
Engaging, Won, Lost), an engage date and a close date, and nothing else: no meetings, no notes, no contacts, no
marketing records. Rows are made thin on purpose where that data set is thin: an opportunity still prospecting
has no date and often no account; an opportunity being engaged has no close date.

Run from the project folder:  python practice/own_data/make_sales_shape.py
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "sales_export"

ACCOUNTS = [
    ("Alderpoint Systems", "technology", 1998, 1420.5, 3100, "United States", ""),
    ("Brackenfield Foods", "retail", 1987, 890.2, 2200, "United States", ""),
    ("Corvane Medical", "medical", 2004, 2310.0, 5400, "United States", ""),
    ("Dunmore Freight", "services", 1979, 455.7, 980, "Canada", ""),
    ("Eastleigh Software", "software", 2011, 310.4, 640, "United States", "Alderpoint Systems"),
    ("Farrowgate Finance", "finance", 1993, 3980.9, 8700, "United States", ""),
    ("Glenhaven Telecom", "telecommunications", 2001, 1765.3, 4100, "Germany", ""),
    ("Hollowell Marketing", "marketing", 2009, 120.8, 260, "United States", ""),
    ("Inverwick Energy", "technology", 1984, 5210.6, 11800, "Norway", ""),
    ("Jessamy Entertainment", "entertainment", 2006, 640.1, 1500, "United States", ""),
    ("Kestrel Lane Retail", "retail", 1996, 2075.5, 6900, "United States", ""),
    ("Lowmoor Employment", "employment", 2013, 88.3, 190, "United States", ""),
]
PRODUCTS = [("Rack Server R1", "R", 1096), ("Rack Server R2", "R", 3393), ("Rack Server R4", "R", 5482), ("Workstation W2", "W", 550), ("Workstation W8", "W", 4821), ("Storage Array S5", "S", 26768), ("Thin Client T1", "T", 55)]
TEAMS = [
    ("Mara Lindqvist", "Dana Okoro", "Central"), ("Theo Barrand", "Dana Okoro", "Central"), ("Priya Venn", "Dana Okoro", "Central"),
    ("Callum Reyes-Ito", "Simone Achter", "East"), ("Noor Haddad", "Simone Achter", "East"), ("Elise Tran", "Simone Achter", "East"),
    ("Jonah Whitcombe", "Ravi Sandoval", "West"), ("Greta Oyelaran", "Ravi Sandoval", "West"),
]
FIRST, LAST = date(2016, 10, 20), date(2017, 12, 27)


def _write(name: str, header: list[str], rows: list[list]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    rng = random.Random(20261206)
    _write("accounts.csv", ["account", "sector", "year_established", "revenue", "employees", "office_location", "subsidiary_of"], [list(row) for row in ACCOUNTS])
    _write("products.csv", ["product", "series", "sales_price"], [list(row) for row in PRODUCTS])
    _write("sales_teams.csv", ["sales_agent", "manager", "regional_office"], [list(row) for row in TEAMS])
    rows = []
    span = (LAST - FIRST).days
    for index in range(240):
        agent = rng.choice(TEAMS)[0]
        product, _, price = rng.choice(PRODUCTS)
        account = rng.choice(ACCOUNTS)[0]
        roll = rng.random()
        engaged = FIRST + timedelta(days=rng.randrange(span - 10))
        if roll < 0.08:  # still prospecting: no date, and often no account yet
            rows.append([f"OPP{index:05d}", agent, product, account if rng.random() < 0.4 else "", "Prospecting", "", "", ""])
        elif roll < 0.26:  # being engaged: no close date; a few have no account
            rows.append([f"OPP{index:05d}", agent, product, account if rng.random() < 0.85 else "", "Engaging", engaged.isoformat(), "", ""])
        else:
            closed = min(LAST, engaged + timedelta(days=rng.randrange(3, 120)))
            won = roll < 0.72
            rows.append([f"OPP{index:05d}", agent, product, account, "Won" if won else "Lost", engaged.isoformat(), closed.isoformat(), round(price * rng.uniform(0.7, 1.2)) if won else 0])
    _write("sales_pipeline.csv", ["opportunity_id", "sales_agent", "product", "account", "deal_stage", "engage_date", "close_date", "close_value"], rows)
    print(f"Wrote {len(ACCOUNTS)} accounts, {len(PRODUCTS)} products, {len(TEAMS)} agents and {len(rows)} opportunities to {OUT}")


if __name__ == "__main__":
    main()
