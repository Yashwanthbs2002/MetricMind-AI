"""The Olist files: where each one goes and which rows are refused."""

from dataclasses import dataclass

from metricmind.ingestion.rules import (
    FIVE_DIGITS,
    MONEY,
    POSITIVE_NUMBER,
    STATE_CODE,
    WHOLE_NUMBER,
    Rule,
    missing,
    not_found,
    not_in_list,
    repeated,
    wrong_date,
    wrong_format,
)


@dataclass(frozen=True)
class Source:
    table: str
    file_name: str
    key: tuple[str, ...]
    columns: dict[str, str]  # column in core: value from staging
    rules: tuple[Rule, ...]


PRODUCT_CATEGORIES = Source(
    table="product_categories",
    file_name="product_category_name_translation.csv",
    key=("category_name",),
    columns={
        "category_name": "product_category_name",
        "category_name_english": "product_category_name_english",
    },
    rules=(
        missing("product_category_name"),
        repeated("product_categories", "product_category_name"),
    ),
)

CUSTOMERS = Source(
    table="customers",
    file_name="olist_customers_dataset.csv",
    key=("customer_id",),
    columns={
        "customer_id": "customer_id",
        "customer_unique_id": "customer_unique_id",
        "zip_code_prefix": "customer_zip_code_prefix",
        "city": "customer_city",
        "state": "customer_state",
    },
    rules=(
        missing("customer_id"),
        repeated("customers", "customer_id"),
        missing("customer_unique_id"),
        missing("customer_zip_code_prefix"),
        wrong_format("customer_zip_code_prefix", FIVE_DIGITS),
        missing("customer_city"),
        missing("customer_state"),
        wrong_format("customer_state", STATE_CODE),
    ),
)

SELLERS = Source(
    table="sellers",
    file_name="olist_sellers_dataset.csv",
    key=("seller_id",),
    columns={
        "seller_id": "seller_id",
        "zip_code_prefix": "seller_zip_code_prefix",
        "city": "seller_city",
        "state": "seller_state",
    },
    rules=(
        missing("seller_id"),
        repeated("sellers", "seller_id"),
        missing("seller_zip_code_prefix"),
        wrong_format("seller_zip_code_prefix", FIVE_DIGITS),
        missing("seller_city"),
        missing("seller_state"),
        wrong_format("seller_state", STATE_CODE),
    ),
)

PRODUCTS = Source(
    table="products",
    file_name="olist_products_dataset.csv",
    key=("product_id",),
    columns={
        "product_id": "product_id",
        "category_name": "product_category_name",
    },
    rules=(
        missing("product_id"),
        repeated("products", "product_id"),
    ),
)

ORDERS = Source(
    table="orders",
    file_name="olist_orders_dataset.csv",
    key=("order_id",),
    columns={
        "order_id": "order_id",
        "customer_id": "customer_id",
        "status": "order_status",
        "purchased_at": "order_purchase_timestamp::timestamp",
        "approved_at": "order_approved_at::timestamp",
        "handed_to_carrier_at": "order_delivered_carrier_date::timestamp",
        "delivered_at": "order_delivered_customer_date::timestamp",
        "estimated_delivery_at": "order_estimated_delivery_date::timestamp",
    },
    rules=(
        missing("order_id"),
        repeated("orders", "order_id"),
        missing("customer_id"),
        not_found("customer_id", "customers"),
        missing("order_status"),
        not_in_list(
            "order_status",
            (
                "created",
                "approved",
                "invoiced",
                "processing",
                "shipped",
                "delivered",
                "canceled",
                "unavailable",
            ),
        ),
        missing("order_purchase_timestamp"),
        wrong_date("order_purchase_timestamp"),
        wrong_date("order_approved_at"),
        wrong_date("order_delivered_carrier_date"),
        wrong_date("order_delivered_customer_date"),
        missing("order_estimated_delivery_date"),
        wrong_date("order_estimated_delivery_date"),
    ),
)

ORDER_ITEMS = Source(
    table="order_items",
    file_name="olist_order_items_dataset.csv",
    key=("order_id", "order_item_id"),
    columns={
        "order_id": "order_id",
        "order_item_id": "order_item_id::integer",
        "product_id": "product_id",
        "seller_id": "seller_id",
        "price": "price::numeric",
        "freight_value": "freight_value::numeric",
    },
    rules=(
        missing("order_id"),
        not_found("order_id", "orders"),
        missing("order_item_id"),
        wrong_format("order_item_id", POSITIVE_NUMBER),
        repeated("order_items", "order_id", "order_item_id"),
        missing("product_id"),
        not_found("product_id", "products"),
        missing("seller_id"),
        not_found("seller_id", "sellers"),
        missing("price"),
        wrong_format("price", MONEY),
        missing("freight_value"),
        wrong_format("freight_value", MONEY),
    ),
)

ORDER_PAYMENTS = Source(
    table="order_payments",
    file_name="olist_order_payments_dataset.csv",
    key=("order_id", "payment_sequential"),
    columns={
        "order_id": "order_id",
        "payment_sequential": "payment_sequential::integer",
        "payment_type": "payment_type",
        "installments": "payment_installments::integer",
        "payment_value": "payment_value::numeric",
    },
    rules=(
        missing("order_id"),
        not_found("order_id", "orders"),
        missing("payment_sequential"),
        wrong_format("payment_sequential", POSITIVE_NUMBER),
        repeated("order_payments", "order_id", "payment_sequential"),
        missing("payment_type"),
        missing("payment_installments"),
        wrong_format("payment_installments", WHOLE_NUMBER),
        missing("payment_value"),
        wrong_format("payment_value", MONEY),
    ),
)

# Parents come first, because a row can only point to a row that is already loaded.
SOURCES = (
    PRODUCT_CATEGORIES,
    CUSTOMERS,
    SELLERS,
    PRODUCTS,
    ORDERS,
    ORDER_ITEMS,
    ORDER_PAYMENTS,
)
