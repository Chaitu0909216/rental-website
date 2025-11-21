from datetime import date, timedelta

from sqlalchemy import desc, func

from .database import db
from .models import Item, Rental, RentalItem


def _default_zero(value):
    return value or 0


def get_dashboard_metrics():
    today = date.today()
    start_window = today - timedelta(days=6)
    start_of_month = today.replace(day=1)

    revenue_today = (
        db.session.query(func.sum(Rental.total_amount))
        .filter(Rental.start_date <= today, Rental.end_date >= today)
        .scalar()
    )

    revenue_month = (
        db.session.query(func.sum(Rental.total_amount))
        .filter(Rental.start_date >= start_of_month)
        .scalar()
    )

    profit_month = (
        db.session.query(func.sum(Rental.estimated_profit))
        .filter(Rental.start_date >= start_of_month)
        .scalar()
    )

    active_contracts = (
        db.session.query(func.count(Rental.id))
        .filter(Rental.status.in_(("booked", "out")))
        .scalar()
    )

    sales_rows = (
        db.session.query(Rental.start_date, func.sum(Rental.total_amount))
        .filter(Rental.start_date >= start_window)
        .group_by(Rental.start_date)
        .order_by(Rental.start_date)
        .all()
    )

    sales_trend = [
        {"date": row[0].strftime("%d %b"), "total": round(row[1], 2)} for row in sales_rows
    ]

    top_items_rows = (
        db.session.query(Item.name, func.sum(RentalItem.quantity).label("qty"))
        .join(RentalItem, RentalItem.item_id == Item.id)
        .group_by(Item.id)
        .order_by(desc("qty"))
        .limit(5)
        .all()
    )

    busiest_dates_rows = (
        db.session.query(Rental.start_date, func.count(Rental.id).label("count"))
        .group_by(Rental.start_date)
        .order_by(desc("count"))
        .limit(5)
        .all()
    )

    low_stock = (
        Item.query.filter(
            Item.quantity_total > 0,
            Item.quantity_available <= Item.quantity_total * 0.3,
        )
        .order_by(Item.quantity_available.asc())
        .all()
    )

    return {
        "revenue_today": round(_default_zero(revenue_today), 2),
        "revenue_month": round(_default_zero(revenue_month), 2),
        "profit_month": round(_default_zero(profit_month), 2),
        "active_contracts": _default_zero(active_contracts),
        "sales_trend": sales_trend,
        "top_items": [{"name": row[0], "quantity": int(row[1])} for row in top_items_rows],
        "busiest_dates": [
            {"date": row[0].strftime("%d %b %Y"), "count": int(row[1])}
            for row in busiest_dates_rows
        ],
        "low_stock_items": low_stock,
    }
