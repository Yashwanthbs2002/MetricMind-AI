# Database schema

Create everything with `python -m metricmind.database.create_tables`. It runs each file in
[sql/](../sql) once, inside one transaction.

| Schema | Content | File |
| --- | --- | --- |
| `core` | Clean business data | 001_create_tables.sql |
| `audit` | Load history and rejected rows | 001_create_tables.sql |
| `staging` | Incoming rows as plain text, before they are checked | 002_create_staging.sql |
| `analytics` | Views with the business terms, and stored results | 003_create_analytics.sql |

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
- The views `order_facts` and `item_facts` define "new customer" and "revenue" once. Every
  metric, check and tool reads them, so two pages can never show two definitions.
- Investigations are stored as `jsonb`. Their content is only read as a whole, and its shape
  still changes, so separate tables would add work without a benefit. Fields that are used in
  filters, such as the metric and the verdict, are normal columns.
- The account `metricmind_reader` can only read. The assistant uses it for everything.
