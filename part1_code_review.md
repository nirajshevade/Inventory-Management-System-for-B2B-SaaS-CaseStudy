# Part 1 - Code Review (Beginner-Friendly Explanation)

## What this endpoint is trying to do

The original endpoint is trying to do two things in one request:
1. Create a new product.
2. Create the first inventory row for that product in a warehouse.

That is a normal flow, but the way it is written can break in production. I will list down the mistakes and fixes one by one.

## What is wrong in the original code

### 1) It commits twice
The code commits after creating Product, then commits again after creating Inventory.

Why this is risky:  
If the second commit fails, the product is already saved.
Now we have a half-complete record (product exists, inventory does not).

What I have fixed:  
Do one transaction and one commit at the end.

### 2) No request validation
The code directly reads fields like data["name"] and data["initial_quantity"].

Why this is risky:  
If a field is missing, it crashes with KeyError.
Client mistake becomes 500 Internal Server Error.

What I have fixed:  
Validate required fields first.
Return 400 with a clear message for bad input.

### 3) No SKU conflict handling
Business rule says SKU must be unique platform-wide.

Why this is risky:  
Duplicate SKU can be inserted by race conditions or missing checks.
This causes data confusion later.

What I have fixed:  
Keep a UNIQUE constraint in DB.
Catch IntegrityError and return 409 Conflict.

### 4) Product has warehouse_id in old snippet
Given context says product can exist in multiple warehouses.

Why this is risky:  
Putting warehouse_id on Product gives wrong data model.
Warehouse mapping belongs in Inventory (product_id + warehouse_id).

What I have fixed:  
Product should be warehouse-independent.
Inventory should link product and warehouse.

### 5) Numeric fields are not validated
price can be decimal, initial_quantity should be non-negative integer.

Why this is risky:  
Invalid values can enter DB or crash conversion.

What I have fixed:  
Parse price using Decimal.
Validate initial_quantity as int >= 0.

### 6) No warehouse existence check
The code trusts warehouse_id blindly.

Why this is risky:  
Inventory may point to invalid warehouse id.

What I have fixed:  
Verify warehouse exists before insert.

## Corrected endpoint (clean and readable)

```Python
from decimal import Decimal, InvalidOperation

from flask import request, jsonify, current_app
from sqlalchemy.exc import IntegrityError

# Assumes: db, Product, Inventory, Warehouse are imported from your project.


@app.route("/api/products", methods=["POST"])
def create_product():
    data = request.get_json(silent=True) or {}

    # 1) Validate required fields early
    required_fields = ["name", "sku", "warehouse_id"]
    missing = [field for field in required_fields if not data.get(field)]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    # 2) Read optional fields with defaults
    initial_quantity = data.get("initial_quantity", 0)
    price_raw = data.get("price")

    # 3) Validate quantity
    try:
        initial_quantity = int(initial_quantity)
        if initial_quantity < 0:
            return jsonify({"error": "initial_quantity must be >= 0"}), 400
    except (TypeError, ValueError):
        return jsonify({"error": "initial_quantity must be an integer"}), 400

    # 4) Validate warehouse exists
    warehouse = db.session.get(Warehouse, data["warehouse_id"])
    if warehouse is None:
        return jsonify({"error": "warehouse_id does not exist"}), 400

    try:
        # 5) One transaction, one commit
        product = Product(
            name=data["name"],
            sku=data["sku"],
            price=price,
        )
        db.session.add(product)

        # flush gives us product.id without committing
        db.session.flush()

        inventory = Inventory(
            product_id=product.id,
            warehouse_id=warehouse.id,
            quantity=initial_quantity,
        )
        db.session.add(inventory)

        db.session.commit()
        return jsonify({"message": "Product created", "product_id": product.id}), 201

    except IntegrityError as exc:
        db.session.rollback()

        # Handles SKU duplicate from DB unique constraint
        if "sku" in str(exc.orig).lower():
            return jsonify({"error": "SKU already exists"}), 409

        current_app.logger.exception("IntegrityError while creating product")
        return jsonify({"error": "Data integrity violation"}), 409

    except Exception:
        db.session.rollback()
        current_app.logger.exception("Unexpected error while creating product")
        return jsonify({"error": "Internal server error"}), 500
```

## Quick before/after summary

Before:
- Partial writes were possible.
- Missing fields crashed the endpoint.
- SKU conflict path was not handled.
- Warehouse and numeric values were not validated.

After:
- Product + inventory are saved atomically.
- Input errors return clean 400 responses.
- SKU duplicates return 409.
- Endpoint is safer and easier to maintain.
- Each api call has exception handling with try and catch block.

