from datetime import datetime

from .database import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Item(TimestampMixin, db.Model):
    __tablename__ = "items"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80))
    description = db.Column(db.Text)
    rental_price_per_day = db.Column(db.Float, nullable=False)
    maintenance_cost_per_day = db.Column(db.Float, default=0)
    image_url = db.Column(db.String(255))
    quantity_total = db.Column(db.Integer, nullable=False, default=0)
    quantity_available = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, default=True)

    rental_items = db.relationship("RentalItem", back_populates="item")

    def mark_reserved(self, quantity: int):
        if quantity > self.quantity_available:
            raise ValueError(f"Not enough {self.name} in stock.")
        self.quantity_available -= quantity

    def mark_returned(self, quantity: int):
        self.quantity_available = min(self.quantity_total, self.quantity_available + quantity)


class Customer(TimestampMixin, db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(32), nullable=False, unique=True)
    email = db.Column(db.String(120))
    address = db.Column(db.String(255))
    notes = db.Column(db.Text)

    rentals = db.relationship("Rental", back_populates="customer")


class Rental(TimestampMixin, db.Model):
    __tablename__ = "rentals"

    STATUS_CHOICES = ("booked", "out", "returned", "cancelled")

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default="booked")
    total_amount = db.Column(db.Float, default=0)
    estimated_profit = db.Column(db.Float, default=0)
    deposit_amount = db.Column(db.Float, default=0)
    channel = db.Column(db.String(20), default="walk-in")
    notes = db.Column(db.Text)
    inventory_reconciled = db.Column(db.Boolean, default=False)

    customer = db.relationship("Customer", back_populates="rentals")
    items = db.relationship("RentalItem", back_populates="rental", cascade="all, delete-orphan")

    def rental_days(self) -> int:
        days = (self.end_date - self.start_date).days + 1
        return max(1, days)

    def recompute_totals(self):
        total_amount = 0.0
        total_cost = 0.0
        for item in self.items:
            item_days = item.days or self.rental_days()
            total_amount += item.unit_price_per_day * item.quantity * item_days
            total_cost += item.maintenance_cost_per_day * item.quantity * item_days

        self.total_amount = round(total_amount, 2)
        self.estimated_profit = round(total_amount - total_cost, 2)


class RentalItem(TimestampMixin, db.Model):
    __tablename__ = "rental_items"

    id = db.Column(db.Integer, primary_key=True)
    rental_id = db.Column(db.Integer, db.ForeignKey("rentals.id"), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price_per_day = db.Column(db.Float, nullable=False)
    maintenance_cost_per_day = db.Column(db.Float, default=0)
    days = db.Column(db.Integer)

    rental = db.relationship("Rental", back_populates="items")
    item = db.relationship("Item", back_populates="rental_items")


class OnlineOrder(TimestampMixin, db.Model):
    __tablename__ = "online_orders"

    STATUS_CHOICES = ("pending", "confirmed", "rejected")

    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(32), nullable=False)
    email = db.Column(db.String(120))
    event_date = db.Column(db.Date, nullable=False)
    rental_start_date = db.Column(db.Date)
    rental_end_date = db.Column(db.Date)
    requested_items = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default="pending")
    notes = db.Column(db.Text)

    def requested_items_list(self):
        """Return the parsed list of requested items stored as JSON text."""
        import json

        try:
            return json.loads(self.requested_items)
        except json.JSONDecodeError:
            return []
