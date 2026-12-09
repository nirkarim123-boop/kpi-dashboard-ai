"""
Generates dummy order data for the KPI dashboard (orders.csv).

- ~1,800 order lines over the last 60 days (well above the 500 minimum)
- 4 regions, 5 product categories, 20 products
- Weekend uplift and a slight upward trend so the charts look realistic

Usage:  python generate_data.py
"""

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
DAYS = 60
OUT = Path(__file__).parent / "orders.csv"

PRODUCTS = {
    "Electronics": [("Wireless Headphones", 59.90), ("USB-C Charger", 19.90),
                    ("Smartwatch", 149.00), ("Mechanical Keyboard", 89.00)],
    "Fashion":     [("Basic T-Shirt", 14.90), ("Running Shoes", 99.90),
                    ("Rain Jacket", 129.00), ("Backpack", 49.90)],
    "Home":        [("Coffee Machine", 79.00), ("Desk Lamp", 34.90),
                    ("Pan Set", 69.90), ("Bed Linen", 44.90)],
    "Books":       [("Bestseller Novel", 12.99), ("Cookbook", 24.90),
                    ("Python Guide", 39.90), ("Travel Guide", 19.90)],
    "Sports":      [("Yoga Mat", 29.90), ("Dumbbells 2x5 kg", 44.90),
                    ("Water Bottle", 16.90), ("Fitness Band", 24.90)],
}
CATEGORY_WEIGHTS = [0.30, 0.25, 0.20, 0.10, 0.15]
REGIONS = ["North", "South", "East", "West"]
REGION_WEIGHTS = [0.30, 0.30, 0.20, 0.20]
CHANNELS = ["Web", "Mobile App", "Marketplace"]


def main() -> None:
    rng = np.random.default_rng(SEED)
    end = date.today() - timedelta(days=1)          # last day = yesterday
    start = end - timedelta(days=DAYS - 1)
    categories = list(PRODUCTS)

    rows, order_id = [], 10_000
    for i in range(DAYS):
        day = start + timedelta(days=i)
        base = 22 + i * 0.12                         # slight growth trend
        if day.weekday() >= 5:                       # weekend uplift
            base *= 1.35
        for _ in range(rng.poisson(base)):
            order_id += 1
            category = rng.choice(categories, p=CATEGORY_WEIGHTS)
            product, price = PRODUCTS[category][rng.integers(0, 4)]
            qty = int(rng.choice([1, 1, 1, 2, 2, 3]))
            rows.append({
                "order_id": order_id,
                "order_date": day.isoformat(),
                "region": rng.choice(REGIONS, p=REGION_WEIGHTS),
                "channel": rng.choice(CHANNELS, p=[0.5, 0.35, 0.15]),
                "category": category,
                "product": product,
                "quantity": qty,
                "unit_price": price,
                "revenue": round(qty * price, 2),
            })

    df = pd.DataFrame(rows)
    df.to_csv(OUT, index=False)
    print(f"{len(df)} rows written to {OUT} ({start} to {end})")


if __name__ == "__main__":
    main()
