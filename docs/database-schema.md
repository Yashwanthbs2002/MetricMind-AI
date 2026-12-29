# Database schema

Status: the tables can be created, and the Olist files can be loaded with `python -m metricmind.ingestion.load_data`.

Create them with `python -m metricmind.database.create_tables`.

The tables are defined in [sql/001_create_tables.sql](../sql/001_create_tables.sql).

- `core` holds clean business data.
- `staging` holds incoming rows as plain text, before they are checked.
- `audit` holds the history of each load and every rejected row.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    ORDERS ||--o{ ORDER_PAYMENTS : "is paid by"
    PRODUCTS ||--o{ ORDER_ITEMS : "is sold as"
    SELLERS ||--o{ ORDER_ITEMS : ships
    PRODUCT_CATEGORIES |o--o{ PRODUCTS : groups
    LOAD_RUNS ||--o{ REJECTED_ROWS : records
```

## Design decisions

- Money is stored as `numeric`, because `float` is not exact.
- Postal codes are stored as text, because numbers lose the first zero.
- `customer_id` is new for every order. `customer_unique_id` identifies the person.
- Reviews and geolocation are not loaded, because no current metric uses them.
