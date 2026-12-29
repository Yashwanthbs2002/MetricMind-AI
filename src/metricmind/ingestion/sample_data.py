"""Create small, INVENTED data in the same format as the Olist files.

It is used by the tests, and to try the application without a Kaggle account. The numbers mean
nothing. Two events are built in, so that there is something to find:

- 20 August 2017: three times the usual orders in the state SP (a business change)
- 10 September 2017: no orders from 08:00 to 20:00 (a data problem)

Run: python -m metricmind.ingestion.sample_data
"""

from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from metricmind.config import PROJECT_ROOT

SAMPLE_FOLDER = PROJECT_ROOT / "data" / "processed" / "sample"
FIRST_DAY, LAST_DAY = date(2017, 1, 5), date(2017, 9, 30)
ORDERS_PER_DAY = 60
SPIKE_DAY, GAP_DAY = date(2017, 8, 20), date(2017, 9, 10)

STATES = {"SP": 0.45, "RJ": 0.2, "MG": 0.2, "BA": 0.15}
CITIES = {"SP": "sao paulo", "RJ": "rio de janeiro", "MG": "belo horizonte", "BA": "salvador"}
CATEGORIES = {
    "beleza_saude": "health_beauty",
    "esporte_lazer": "sports_leisure",
    "brinquedos": "toys",
    "relogios_presentes": "watches_gifts",
}
PRODUCTS = 80


def write_sample_files(folder: Path, seed: int = 42) -> int:
    """Write the seven files. Return the number of orders."""
    rng = np.random.default_rng(seed)
    folder.mkdir(parents=True, exist_ok=True)

    categories = list(CATEGORIES)
    prices = rng.uniform(20, 200, PRODUCTS).round(2)
    orders = _make_orders(rng)
    count = len(orders)
    order_ids = [f"sample-order-{n}" for n in range(count)]
    customer_ids = [f"sample-customer-{n}" for n in range(count)]
    products = rng.integers(PRODUCTS, size=count)
    delivered = orders["purchased_at"] + pd.to_timedelta(rng.uniform(5, 15, count), unit="D")

    files = {
        "product_category_name_translation": {
            "product_category_name": categories,
            "product_category_name_english": list(CATEGORIES.values()),
        },
        "olist_customers_dataset": {
            "customer_id": customer_ids,
            # About one person in twenty orders more than once.
            "customer_unique_id": [
                f"sample-person-{rng.integers(max(n, 1)) if rng.random() < 0.05 else n}"
                for n in range(count)
            ],
            "customer_zip_code_prefix": ["01001"] * count,
            "customer_city": orders["state"].map(CITIES),
            "customer_state": orders["state"],
        },
        "olist_sellers_dataset": {
            "seller_id": ["sample-seller-1"],
            "seller_zip_code_prefix": ["01001"],
            "seller_city": ["sao paulo"],
            "seller_state": ["SP"],
        },
        "olist_products_dataset": {
            "product_id": [f"sample-product-{n}" for n in range(PRODUCTS)],
            "product_category_name": [categories[n % len(categories)] for n in range(PRODUCTS)],
            **dict.fromkeys(
                (
                    "product_name_lenght", "product_description_lenght", "product_photos_qty",
                    "product_weight_g", "product_length_cm", "product_height_cm",
                    "product_width_cm",
                ),
                [1] * PRODUCTS,
            ),
        },
        "olist_orders_dataset": {
            "order_id": order_ids,
            "customer_id": customer_ids,
            "order_status": ["delivered"] * count,
            "order_purchase_timestamp": orders["purchased_at"],
            "order_approved_at": orders["purchased_at"],
            "order_delivered_carrier_date": orders["purchased_at"] + timedelta(days=2),
            "order_delivered_customer_date": delivered.dt.floor("s"),
            "order_estimated_delivery_date": orders["purchased_at"].dt.floor("D")
            + timedelta(days=20),
        },
        "olist_order_items_dataset": {
            "order_id": order_ids,
            "order_item_id": [1] * count,
            "product_id": [f"sample-product-{n}" for n in products],
            "seller_id": ["sample-seller-1"] * count,
            "shipping_limit_date": orders["purchased_at"] + timedelta(days=5),
            "price": prices[products],
            "freight_value": [10.0] * count,
        },
        "olist_order_payments_dataset": {
            "order_id": order_ids,
            "payment_sequential": [1] * count,
            "payment_type": ["credit_card"] * count,
            "payment_installments": [1] * count,
            "payment_value": (prices[products] + 10).round(2),
        },
    }  # fmt: skip
    for name, columns in files.items():
        pd.DataFrame(columns).to_csv(folder / f"{name}.csv", index=False)
    return count


def _make_orders(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for n in range((LAST_DAY - FIRST_DAY).days + 1):
        day = FIRST_DAY + timedelta(days=n)
        usual = ORDERS_PER_DAY * (0.8 if day.weekday() >= 5 else 1)
        states = list(rng.choice(list(STATES), size=rng.poisson(usual), p=list(STATES.values())))
        if day == SPIKE_DAY:
            states += ["SP"] * int(usual * 2)
        for state in states:
            # Most orders arrive during the day.
            seconds = int(rng.triangular(0, 15, 24) * 3600) % 86_400
            moment = datetime.combine(day, time()) + timedelta(seconds=seconds)
            if day == GAP_DAY and 8 <= moment.hour < 20:
                continue
            rows.append((moment, state))
    return pd.DataFrame(sorted(rows), columns=["purchased_at", "state"])


def main() -> None:
    count = write_sample_files(SAMPLE_FOLDER)
    print(f"Wrote {count:,} invented orders to {SAMPLE_FOLDER}")


if __name__ == "__main__":
    main()
