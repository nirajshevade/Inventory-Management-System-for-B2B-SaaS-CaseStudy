"""
Part 3 - Low-stock alerts endpoint

Endpoint:
GET /api/companies/<company_id>/alerts/low-stock

Assumptions:
1) "Recent sales activity" means at least one SALE transaction in the last 30 days.
2) quantity_change in SALE transactions may be stored as negative; abs() is used for sales totals.
3) low_stock_threshold is stored on Inventory (per warehouse-product row).
4) One product has one primary supplier (Product.supplier_id).
"""

from datetime import datetime, timedelta
from math import ceil

from flask import Blueprint, current_app, jsonify
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from models import (
    db,
    Company,
    Warehouse,
    Supplier,
    Product,
    Inventory,
    InventoryTransaction,
)

alerts_bp = Blueprint("alerts", __name__)


def _calculate_days_until_stockout(current_stock, sales_qty_30d):
    """
    Formula:
    daily_average_sales = sales_qty_30d / 30
    days_until_stockout = current_stock / daily_average_sales

    Returns None if daily average is zero (division-by-zero guard).
    Returns 0 if stock is already zero.
    """
    daily_average_sales = float(sales_qty_30d or 0) / 30.0
    if daily_average_sales <= 0:
        return None

    stock = float(current_stock or 0)
    if stock <= 0:
        return 0

    return int(ceil(stock / daily_average_sales))


@alerts_bp.route("/api/companies/<int:company_id>/alerts/low-stock", methods=["GET"])
def get_low_stock_alerts(company_id):
    try:
        # 1) Validate company existence and return 404 if not found.
        company_exists = db.session.query(Company.id).filter(Company.id == company_id).first()
        if company_exists is None:
            return jsonify({"error": "Company not found"}), 404

        thirty_days_ago = datetime.utcnow() - timedelta(days=30)

        # 2) Aggregate recent sales per inventory row.
        # sale_txn_count enforces "at least one SALE in last 30 days".
        recent_sales_subquery = (
            db.session.query(
                InventoryTransaction.inventory_id.label("inventory_id"),
                func.count(InventoryTransaction.id).label("sale_txn_count"),
                func.coalesce(
                    func.sum(func.abs(InventoryTransaction.quantity_change)),
                    0,
                ).label("sales_qty_30d"),
            )
            .filter(
                InventoryTransaction.transaction_type == "SALE",
                InventoryTransaction.created_at >= thirty_days_ago,
            )
            .group_by(InventoryTransaction.inventory_id)
            .subquery()
        )

        # 3) Main alert query with simple joins and explicit filters.
        # - scoped to company
        # - low stock condition
        # - has recent sales activity
        rows = (
            db.session.query(
                Product.id.label("product_id"),
                Product.name.label("product_name"),
                Product.sku.label("sku"),
                Warehouse.id.label("warehouse_id"),
                Warehouse.name.label("warehouse_name"),
                Inventory.quantity.label("current_stock"),
                Inventory.low_stock_threshold.label("threshold"),
                recent_sales_subquery.c.sales_qty_30d.label("sales_qty_30d"),
                Supplier.id.label("supplier_id"),
                Supplier.name.label("supplier_name"),
                Supplier.contact_email.label("supplier_contact_email"),
            )
            .join(Inventory, Inventory.product_id == Product.id)
            .join(Warehouse, Warehouse.id == Inventory.warehouse_id)
            .join(recent_sales_subquery, recent_sales_subquery.c.inventory_id == Inventory.id)
            .outerjoin(Supplier, Supplier.id == Product.supplier_id)
            .filter(
                Product.company_id == company_id,
                Warehouse.company_id == company_id,
                Inventory.low_stock_threshold.isnot(None),
                Inventory.quantity <= Inventory.low_stock_threshold,
                recent_sales_subquery.c.sale_txn_count > 0,
            )
            .order_by(
                (Inventory.low_stock_threshold - Inventory.quantity).desc(),
                Product.id.asc(),
                Warehouse.id.asc(),
            )
            .all()
        )

        # 4) Build response payload in the required format.
        alerts = []
        for row in rows:
            alerts.append(
                {
                    "product_id": row.product_id,
                    "product_name": row.product_name,
                    "sku": row.sku,
                    "warehouse_id": row.warehouse_id,
                    "warehouse_name": row.warehouse_name,
                    "current_stock": int(row.current_stock),
                    "threshold": int(row.threshold),
                    "days_until_stockout": _calculate_days_until_stockout(
                        row.current_stock,
                        row.sales_qty_30d,
                    ),
                    "supplier": {
                        "id": row.supplier_id,
                        "name": row.supplier_name,
                        "contact_email": row.supplier_contact_email,
                    },
                }
            )

        return jsonify({"alerts": alerts, "total_alerts": len(alerts)}), 200

    except SQLAlchemyError:
        current_app.logger.exception(
            "Database error while fetching low-stock alerts for company_id=%s",
            company_id,
        )
        return jsonify({"error": "Internal server error"}), 500
    except Exception:
        current_app.logger.exception(
            "Unexpected error while fetching low-stock alerts for company_id=%s",
            company_id,
        )
        return jsonify({"error": "Internal server error"}), 500
