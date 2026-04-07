# Shared Assumptions and Live Discussion Notes

## Assumptions Used Across All Parts

1. SKU must be unique across the full platform (global uniqueness), not just within a company.
2. Product can be stored in many warehouses; stock is represented by `inventory` rows, not a `warehouse_id` on `product`.
3. `low_stock_threshold` is owned by each inventory row (warehouse-product specific).
4. "Recent sales activity" means at least one `SALE` transaction in the last 30 days.
5. `quantity_change` in transactions may be signed; SALE values may be negative, so absolute value is used for sales totals.
6. A product has one primary supplier for alert payloads.
7. `days_until_stockout` uses 30-day average sales velocity and returns `null` if the daily average is 0.

## Live Session Talking Points

1. Why one transaction is mandatory in Part 1:
   It prevents partial writes where product creation succeeds but inventory creation fails.
2. Why constraints belong in DB and app:
   App-level checks improve UX; DB constraints protect against race conditions.
3. Why `inventory_transaction` is append-only:
   It preserves auditability and supports analytics like rolling sales velocity.
4. Why the Part 3 query uses a sales aggregation subquery:
   It keeps the endpoint readable and avoids N+1 lookup patterns.
5. Edge-case behavior:
   zero daily sales -> `days_until_stockout = null`, unknown company -> 404, unexpected errors -> 500.

## Alternative Approaches You Can Mention

1. Use configurable sales windows (for example 14/30/60 days) per company or product type.
2. Add pagination and sorting options if alert volume grows large.
3. Move alert generation to a materialized view or scheduled job if query cost becomes high.
4. Support many-to-many product-supplier relationships with preferred supplier priority.
