from datetime import date, timedelta

from .app import app, db, Item, Customer, Rental, RentalItem  # type: ignore


def run():
    with app.app_context():
        if Item.query.count():
            print("Database already has data. Skipping seeding.")
            return

        chairs = Item(
            name="Banquet Chair",
            category="Furniture",
            description="Padded chairs for wedding seating",
            rental_price_per_day=12,
            maintenance_cost_per_day=2,
            quantity_total=500,
            quantity_available=500,
        )
        tables = Item(
            name="Buffet Table",
            category="Furniture",
            description="6-foot tables",
            rental_price_per_day=90,
            maintenance_cost_per_day=10,
            quantity_total=60,
            quantity_available=60,
        )
        speakers = Item(
            name="PA Speaker",
            category="Audio",
            description="1000W powered speakers",
            rental_price_per_day=450,
            maintenance_cost_per_day=60,
            quantity_total=12,
            quantity_available=12,
        )
        db.session.add_all([chairs, tables, speakers])

        customer = Customer(
            full_name="Sita Reddy",
            phone="9876543210",
            email="sita@example.com",
            address="Lakshmi Nagar, Karimnagar",
        )
        db.session.add(customer)
        db.session.flush()

        rental = Rental(
            customer=customer,
            start_date=date.today(),
            end_date=date.today() + timedelta(days=2),
            status="booked",
            channel="phone",
            deposit_amount=1000,
        )
        db.session.add(rental)
        db.session.flush()

        rental_items = [
            RentalItem(
                rental=rental,
                item=chairs,
                quantity=200,
                unit_price_per_day=chairs.rental_price_per_day,
                maintenance_cost_per_day=chairs.maintenance_cost_per_day,
                days=3,
            ),
            RentalItem(
                rental=rental,
                item=speakers,
                quantity=2,
                unit_price_per_day=speakers.rental_price_per_day,
                maintenance_cost_per_day=speakers.maintenance_cost_per_day,
                days=3,
            ),
        ]

        for rental_item in rental_items:
            rental_item.item.mark_reserved(rental_item.quantity)
            db.session.add(rental_item)

        rental.recompute_totals()

        db.session.commit()
        print("Seed data inserted.")


if __name__ == "__main__":
    run()
