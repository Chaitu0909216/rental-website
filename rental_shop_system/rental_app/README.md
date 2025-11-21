## Rental Shop System

Digitise day-to-day operations for a rural rental business that supplies wedding and function essentials (chairs, tables, audio gear, cooling equipment, etc.). The tool replaces paper bills with an end-to-end workflow covering inventory, rentals, analytics, and an online booking form customers can use from their phone.

### Features
- **Inventory management** – track each item’s total stock, live availability, rental pricing, and maintenance cost per day.
- **Rental ledger** – capture customer/contact details, booking window, deposit, channel, and the list of rented items. Stock levels are automatically debited/reserved and replenished when a rental is marked returned.
- **Analytics dashboard** – surface sales/profit totals, a 7-day revenue trend, top rented items, busiest dates, and low-stock alerts so the owner can see which items/dates perform best.
- **Online order intake** – share `/online-order` with customers so they can request items digitally. Incoming requests show up on the admin side for confirmation.
- **SQLite storage** – all information is persisted locally via Flask + SQLAlchemy so the app runs offline on a basic laptop.

### Project layout
```
rental_app/
├── app.py                # Flask app factory + routes
├── analytics.py          # Metrics helpers for dashboard insights
├── database.py           # SQLAlchemy instance wiring
├── models.py             # Item, Customer, Rental, RentalItem, OnlineOrder models
├── seed_data.py          # Optional script to populate demo data
├── static/style.css      # Minimal styling
├── templates/            # Jinja templates (dashboard, inventory, rentals, orders)
└── requirements.txt      # Python dependencies
```

### Getting started
1. **Create a virtual environment**
   ```bash
   cd rental_app
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   ```
2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
3. **(Optional) Seed demo data**
   ```bash
   python -m rental_app.seed_data
   ```
4. **Run the web app**
   ```bash
   flask --app rental_app.app --debug run
   ```
   or
   ```bash
   python -m rental_app.app
   ```
5. Open `http://127.0.0.1:5000` for the dashboard, `/items` for inventory, `/rentals/new` to record a booking, and `/online-order` to share the public booking form with customers.

### Implementation notes
- Metrics are recalculated live using SQL aggregates, so the dashboard always reflects the current database.
- Profit is estimated per rental by subtracting each item’s maintenance cost per day from the rental income—tweak the logic in `models.Rental.recompute_totals` if the client uses a different cost model.
- Online orders are stored in their own table so staff can approve/convert them into rentals. Converting an order into a rental can be automated later by reusing the same models.
- The UI intentionally stays lightweight (vanilla JS) so it runs offline and can be customised easily in VS Code.

### Next steps (optional enhancements)
1. Add authentication so staff/customer portals are separated.
2. Attach file uploads (e.g., signed agreements or payment receipts) per rental.
3. Send WhatsApp/SMS reminders automatically when a booking is due.
4. Export analytics to Excel/PDF for monthly reporting.
