import json
import os
import sys
from datetime import datetime, date
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for, current_app
from sqlalchemy.orm import joinedload
from werkzeug.utils import secure_filename
from uuid import uuid4

if __package__:
    from .analytics import get_dashboard_metrics
    from .database import db, init_app as init_db
    from .models import Customer, Item, OnlineOrder, Rental, RentalItem
else:  # pragma: no cover - support running as `python rental_app/app.py`
    sys.path.append(str(Path(__file__).resolve().parent))
    from analytics import get_dashboard_metrics  # type: ignore
    from database import db, init_app as init_db  # type: ignore
    from models import Customer, Item, OnlineOrder, Rental, RentalItem  # type: ignore


def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL", "sqlite:///rental_shop.db"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key")
    upload_folder = os.path.join(app.static_folder, "uploads")
    os.makedirs(upload_folder, exist_ok=True)
    app.config["UPLOAD_FOLDER"] = upload_folder

    init_db(app)
    register_routes(app)
    return app


ITEM_IMAGE_PATTERNS = [
    ("chair", "images/gallery/asset_03.jpg"),
    ("cocktail", "images/gallery/asset_02.jpg"),
    ("table", "images/gallery/asset_07.jpg"),
    ("tent", "images/gallery/asset_08.jpg"),
    ("light", "images/gallery/asset_05.jpg"),
    ("sofa", "images/gallery/asset_06.jpg"),
    ("fan", "images/gallery/asset_10.jpg"),
    ("cooler", "images/gallery/asset_18.jpg"),
    ("stage", "images/gallery/asset_19.jpg"),
    ("speaker", "images/gallery/asset_09.jpg"),
    ("generator", "images/gallery/asset_16.jpg"),
]

DEFAULT_ITEM_IMAGE = "images/gallery/asset_01.jpg"


def _resolve_item_image(item: Item) -> str:
    if item.image_url:
        return item.image_url
    searchable = f"{item.name} {item.category or ''}".lower()
    for keyword, path in ITEM_IMAGE_PATTERNS:
        if keyword in searchable:
            return path
    return DEFAULT_ITEM_IMAGE


def _save_uploaded_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None
    filename = secure_filename(file_storage.filename)
    if not filename:
        return None
    _, ext = os.path.splitext(filename)
    if not ext:
        ext = ".jpg"
    new_name = f"{uuid4().hex}{ext}"
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_folder, exist_ok=True)
    save_path = os.path.join(upload_folder, new_name)
    file_storage.save(save_path)
    return f"uploads/{new_name}"


def register_routes(app: Flask):
    @app.route("/")
    def dashboard():
        metrics = get_dashboard_metrics()
        rentals = Rental.query.order_by(Rental.created_at.desc()).limit(5).all()
        orders = OnlineOrder.query.order_by(OnlineOrder.created_at.desc()).limit(5).all()
        return render_template(
            "dashboard.html", metrics=metrics, recent_rentals=rentals, recent_orders=orders
        )

    @app.route("/items", methods=["GET", "POST"])
    def manage_items():
        if request.method == "POST":
            try:
                rental_price = float(request.form["rental_price_per_day"])
                quantity_total = int(request.form["quantity_total"])
                maintenance_cost = float(request.form.get("maintenance_cost_per_day", 0))
            except (ValueError, KeyError):
                flash("Please provide valid numeric values for price and quantity.", "error")
                return redirect(url_for("manage_items"))

            image_url = request.form.get("image_url", "").strip() or None
            upload_path = _save_uploaded_image(request.files.get("image_file"))
            image_reference = upload_path or image_url

            item = Item(
                name=request.form["name"].strip(),
                category=request.form.get("category", "").strip(),
                description=request.form.get("description", "").strip(),
                rental_price_per_day=rental_price,
                maintenance_cost_per_day=maintenance_cost,
                image_url=image_reference,
                quantity_total=quantity_total,
                quantity_available=quantity_total,
            )
            db.session.add(item)
            db.session.commit()
            flash("Item added successfully.", "success")
            return redirect(url_for("manage_items"))

        items = Item.query.order_by(Item.name.asc()).all()

        item_cards = [{"model": item, "image": _resolve_item_image(item)} for item in items]

        return render_template(
            "items.html",
            items=items,
            item_cards=item_cards,
        )

    @app.post("/items/<int:item_id>/update")
    def update_item(item_id: int):
        item = Item.query.get_or_404(item_id)
        try:
            rental_price = float(request.form.get("rental_price_per_day", item.rental_price_per_day))
            maintenance_cost = float(
                request.form.get("maintenance_cost_per_day", item.maintenance_cost_per_day)
            )
            quantity_total = int(request.form.get("quantity_total", item.quantity_total))
            quantity_available = int(
                request.form.get("quantity_available", item.quantity_available)
            )
        except ValueError:
            flash("Invalid numeric values for item update.", "error")
            return redirect(url_for("manage_items"))

        quantity_available = min(quantity_available, quantity_total)
        item.rental_price_per_day = rental_price
        item.maintenance_cost_per_day = maintenance_cost
        item.quantity_total = quantity_total
        item.quantity_available = quantity_available

        new_upload = _save_uploaded_image(request.files.get("image_file"))
        if new_upload:
            item.image_url = new_upload
        else:
            url_value = request.form.get("image_url", "").strip()
            if url_value:
                item.image_url = url_value
        db.session.commit()
        flash("Item updated.", "success")
        return redirect(url_for("manage_items"))

    @app.route("/rentals")
    def rentals_list():
        rentals = (
            Rental.query.options(
                joinedload(Rental.customer),
                joinedload(Rental.items).joinedload(RentalItem.item),
            )
            .order_by(Rental.start_date.desc())
            .all()
        )
        items = Item.query.order_by(Item.name).all()
        return render_template("rentals.html", rentals=rentals, items=items)

    @app.route("/rentals/new", methods=["GET", "POST"])
    def new_rental():
        items = Item.query.filter_by(is_active=True).order_by(Item.name).all()
        if not items:
            flash("Add items to the catalog before creating rentals.", "error")
            return redirect(url_for("manage_items"))

        if request.method == "POST":
            form = request.form
            try:
                start_date = datetime.strptime(form["start_date"], "%Y-%m-%d").date()
                end_date = datetime.strptime(form["end_date"], "%Y-%m-%d").date()
            except (ValueError, KeyError):
                flash("Invalid dates supplied.", "error")
                return redirect(url_for("new_rental"))

            if end_date < start_date:
                flash("End date cannot be before start date.", "error")
                return redirect(url_for("new_rental"))

            customer = Customer.query.filter_by(phone=form["phone"].strip()).first()
            if not customer:
                customer = Customer(
                    full_name=form["customer_name"].strip(),
                    phone=form["phone"].strip(),
                    email=form.get("email", "").strip(),
                    address=form.get("address", "").strip(),
                )
                db.session.add(customer)
                db.session.flush()
            else:
                customer.full_name = form["customer_name"].strip()
                customer.email = form.get("email", customer.email)
                customer.address = form.get("address", customer.address)

            rental = Rental(
                customer=customer,
                start_date=start_date,
                end_date=end_date,
                status=form.get("status", "booked"),
                deposit_amount=float(form.get("deposit_amount", 0) or 0),
                channel=form.get("channel", "walk-in"),
                notes=form.get("notes", "").strip(),
            )
            db.session.add(rental)

            item_ids = request.form.getlist("item_id")
            quantities = request.form.getlist("quantity")

            if not item_ids:
                flash("Select at least one item for the rental.", "error")
                return redirect(url_for("new_rental"))

            for item_id, qty in zip(item_ids, quantities):
                if not item_id or not qty:
                    continue
                item = Item.query.get(int(item_id))
                quantity = int(qty)
                if quantity <= 0:
                    continue
                if not item:
                    continue
                if item.quantity_available < quantity:
                    flash(f"Not enough {item.name} available.", "error")
                    db.session.rollback()
                    return redirect(url_for("new_rental"))

                item.mark_reserved(quantity)
                rental_item = RentalItem(
                    rental=rental,
                    item=item,
                    quantity=quantity,
                    unit_price_per_day=item.rental_price_per_day,
                    maintenance_cost_per_day=item.maintenance_cost_per_day,
                    days=(rental.end_date - rental.start_date).days + 1,
                )
                db.session.add(rental_item)

            rental.recompute_totals()
            db.session.commit()
            flash("Rental recorded successfully.", "success")
            return redirect(url_for("rentals_list"))

        customers = Customer.query.order_by(Customer.full_name).all()
        return render_template(
            "rental_form.html", items=items, customers=customers, today=date.today()
        )

    @app.post("/rentals/<int:rental_id>/status")
    def update_rental_status(rental_id: int):
        rental = Rental.query.get_or_404(rental_id)
        status = request.form.get("status", rental.status)
        if status not in Rental.STATUS_CHOICES:
            flash("Invalid rental status.", "error")
            return redirect(url_for("rentals_list"))

        previous_status = rental.status
        rental.status = status

        if status == "returned" and not rental.inventory_reconciled:
            for rental_item in rental.items:
                rental_item.item.mark_returned(rental_item.quantity)
            rental.inventory_reconciled = True

        if previous_status == "returned" and status != "returned" and rental.inventory_reconciled:
            rental.inventory_reconciled = False

        db.session.commit()
        flash("Rental status updated.", "success")
        return redirect(url_for("rentals_list"))

    @app.route("/online-order", methods=["GET", "POST"])
    def online_order():
        items = Item.query.filter_by(is_active=True).order_by(Item.name).all()
        display_items = [
            {
                "id": item.id,
                "name": item.name,
                "available": item.quantity_available,
                "price": item.rental_price_per_day,
                "image": _resolve_item_image(item),
            }
            for item in items
        ]
        if request.method == "POST":
            form = request.form
            try:
                event_date = datetime.strptime(form["event_date"], "%Y-%m-%d").date()
                rental_start = datetime.strptime(form["rental_start_date"], "%Y-%m-%d").date()
                rental_end = datetime.strptime(form["rental_end_date"], "%Y-%m-%d").date()
            except (ValueError, KeyError):
                flash("Enter valid event and rental dates.", "error")
                return redirect(url_for("online_order"))

            if rental_end < rental_start:
                flash("Rental end date cannot be before start date.", "error")
                return redirect(url_for("online_order"))

            requested_items_payload = []
            for item_id, qty in zip(form.getlist("item_id"), form.getlist("quantity")):
                if not item_id or not qty:
                    continue
                item = Item.query.get(int(item_id))
                if not item:
                    continue
                requested_items_payload.append(
                    {
                        "item_id": item.id,
                        "name": item.name,
                        "quantity": int(qty),
                        "unit_price_per_day": item.rental_price_per_day,
                    }
                )

            if not requested_items_payload:
                flash("Add at least one item to the request.", "error")
                return redirect(url_for("online_order"))

            order = OnlineOrder(
                customer_name=form["customer_name"].strip(),
                phone=form["phone"].strip(),
                email=form.get("email", "").strip(),
                event_date=event_date,
                rental_start_date=rental_start,
                rental_end_date=rental_end,
                requested_items=json.dumps(requested_items_payload),
                notes=form.get("notes", "").strip(),
            )
            db.session.add(order)
            db.session.commit()
            flash("Request submitted! We will confirm shortly.", "success")
            return redirect(url_for("online_order"))

        return render_template("online_order.html", display_items=display_items)

    @app.route("/orders")
    def orders_list():
        orders = OnlineOrder.query.order_by(OnlineOrder.created_at.desc()).all()
        return render_template("orders.html", orders=orders)

    @app.post("/orders/<int:order_id>/status")
    def update_order_status(order_id: int):
        order = OnlineOrder.query.get_or_404(order_id)
        status = request.form.get("status", order.status)
        if status not in OnlineOrder.STATUS_CHOICES:
            flash("Invalid order status.", "error")
            return redirect(url_for("orders_list"))
        order.status = status
        db.session.commit()
        flash("Order updated.", "success")
        return redirect(url_for("orders_list"))

app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
