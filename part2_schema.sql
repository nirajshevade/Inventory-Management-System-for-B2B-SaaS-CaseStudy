-- Part 2 - Database Design (PostgreSQL DDL)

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
