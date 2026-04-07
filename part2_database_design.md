# Part 2 - Database Design

## 1) Schema Design (PostgreSQL DDL)

```sql
-- Core entities

CREATE TABLE company (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE warehouse (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES company(id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (company_id, name)
);

CREATE TABLE supplier (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    contact_email VARCHAR(254),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE product (
    id BIGSERIAL PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES company(id) ON DELETE CASCADE,
    supplier_id BIGINT REFERENCES supplier(id) ON DELETE SET NULL,
    sku VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    product_type VARCHAR(50) NOT NULL DEFAULT 'STANDARD',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE inventory (
    id BIGSERIAL PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES product(id) ON DELETE CASCADE,
    warehouse_id BIGINT NOT NULL REFERENCES warehouse(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    low_stock_threshold INTEGER NOT NULL DEFAULT 0 CHECK (low_stock_threshold >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (product_id, warehouse_id)
);

CREATE TYPE inventory_transaction_type AS ENUM ('SALE', 'RESTOCK');

CREATE TABLE inventory_transaction (
    id BIGSERIAL PRIMARY KEY,
    inventory_id BIGINT NOT NULL REFERENCES inventory(id) ON DELETE CASCADE,
    transaction_type inventory_transaction_type NOT NULL,
    quantity_change INTEGER NOT NULL CHECK (quantity_change <> 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Bundle support

CREATE TABLE product_bundle_item (
    bundle_product_id BIGINT NOT NULL REFERENCES product(id) ON DELETE CASCADE,
    component_product_id BIGINT NOT NULL REFERENCES product(id) ON DELETE RESTRICT,
    component_quantity NUMERIC(12, 3) NOT NULL CHECK (component_quantity > 0),
    PRIMARY KEY (bundle_product_id, component_product_id),
    CHECK (bundle_product_id <> component_product_id)
);

-- Indexes for common reads

CREATE INDEX idx_warehouse_company_id ON warehouse(company_id);
CREATE INDEX idx_product_company_id ON product(company_id);
CREATE INDEX idx_product_supplier_id ON product(supplier_id);
CREATE INDEX idx_inventory_warehouse_id ON inventory(warehouse_id);
CREATE INDEX idx_inventory_product_id ON inventory(product_id);
CREATE INDEX idx_inventory_transaction_inventory_created
    ON inventory_transaction(inventory_id, created_at DESC);

-- Fast path for "recent SALE activity" queries used in low-stock alerts
CREATE INDEX idx_inventory_transaction_sale_recent
    ON inventory_transaction(inventory_id, created_at DESC)
    WHERE transaction_type = 'SALE';
```

## 2) Relationship Summary

1. One `company` has many `warehouses`.
2. One `company` has many `products`.
3. One `supplier` can supply many `products` (current assumption: single primary supplier per product).
4. `inventory` is the bridge between `product` and `warehouse` and stores stock + threshold per warehouse.
5. `inventory_transaction` keeps an append-only log of stock movement over time.
6. `product_bundle_item` models bundle composition (bundle product contains component products).

## 3) Missing Requirements and Questions for Product Team

1. Is SKU uniqueness global across all companies, or unique per company?
2. Can a product have multiple suppliers, and if yes, how do we choose the supplier returned in API alerts?
3. Is `low_stock_threshold` always per warehouse-product inventory row, or can product type define a default threshold?
4. Should `quantity_change` sign be enforced by transaction type (for example SALE negative, RESTOCK positive), or always positive with semantic meaning from type?
5. Are bundles recursive (bundle containing another bundle), and do we need cycle prevention at write time?
6. Should deleted products/warehouses be hard deleted or soft deleted for audit/history retention?
7. What is the exact definition of "recent sales activity" (fixed 30 days, configurable window, timezone rules)?

## 4) Design Decisions and Justification

1. `inventory` uses `UNIQUE(product_id, warehouse_id)` to prevent duplicate stock rows for the same warehouse-product pair.
2. Non-negative checks on `quantity` and `low_stock_threshold` prevent invalid business states at the DB layer.
3. `inventory_transaction` is append-only to preserve historical stock movement and enable analytics.
4. Partial index on SALE transactions supports low-stock endpoint performance without over-indexing non-SALE events.
5. Bundle modeling is normalized via `product_bundle_item`, which keeps component quantities explicit and queryable.
6. `supplier_id` on product keeps the API response simple (single reorder contact) while leaving room for future many-to-many extension.

## 5) Assumptions Used in This Design

1. Current SKU rule is global uniqueness across platform.
2. Each product has one primary supplier used in low-stock alerts.
3. Inventory threshold is maintained per warehouse-product row.
4. Transaction history is required and must be queryable by recent time windows.