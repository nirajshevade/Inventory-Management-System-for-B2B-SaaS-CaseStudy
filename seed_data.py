from datetime import datetime, timedelta

from app import create_app
from models import (
    db,
    Company,
    Warehouse,
    Supplier,
    Product,
    Inventory,
    InventoryTransaction,
)


def seed_demo_data():
    app = create_app()

    with app.app_context():
        db.create_all()

        company = Company.query.filter_by(name="Demo Co").first()
        if company is None:
            company = Company(name="Demo Co")
            db.session.add(company)
            db.session.flush()

        warehouse = Warehouse.query.filter_by(company_id=company.id, name="Main Warehouse").first()
        if warehouse is None:
            warehouse = Warehouse(company_id=company.id, name="Main Warehouse")
            db.session.add(warehouse)
            db.session.flush()

        supplier = Supplier.query.filter_by(name="Supplier Corp").first()
        if supplier is None:
            supplier = Supplier(name="Supplier Corp", contact_email="orders@supplier.com")
            db.session.add(supplier)
            db.session.flush()

        product = Product.query.filter_by(sku="WID-001").first()
        if product is None:
            product = Product(
                company_id=company.id,
                supplier_id=supplier.id,
                sku="WID-001",
                name="Widget A",
            )
            db.session.add(product)
            db.session.flush()

        inventory = Inventory.query.filter_by(product_id=product.id, warehouse_id=warehouse.id).first()
        if inventory is None:
            inventory = Inventory(
                product_id=product.id,
                warehouse_id=warehouse.id,
                quantity=5,
                low_stock_threshold=20,
            )
            db.session.add(inventory)
            db.session.flush()
        else:
            inventory.quantity = 5
            inventory.low_stock_threshold = 20

        recent_sale = (
            InventoryTransaction.query.filter_by(
                inventory_id=inventory.id,
                transaction_type="SALE",
            )
            .order_by(InventoryTransaction.created_at.desc())
            .first()
        )

        if recent_sale is None or recent_sale.created_at < datetime.utcnow() - timedelta(days=30):
            db.session.add(
                InventoryTransaction(
                    inventory_id=inventory.id,
                    transaction_type="SALE",
                    quantity_change=-30,
                    created_at=datetime.utcnow() - timedelta(days=3),
                )
            )

        db.session.commit()
        print(f"Seed complete. Use company_id={company.id} in Postman.")


if __name__ == "__main__":
    seed_demo_data()
