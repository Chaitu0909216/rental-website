from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

db = SQLAlchemy()


def init_app(app):
    """Attach SQLAlchemy to the Flask app and create tables."""
    db.init_app(app)
    with app.app_context():
        db.create_all()
        _ensure_schema()


def _ensure_schema():
    """Make sure newer optional columns exist when running on SQLite."""
    with db.engine.connect() as conn:
        def has_column(table, column):
            info = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
            return any(row[1] == column for row in info)

        statements = []
        if not has_column("online_orders", "rental_start_date"):
            statements.append("ALTER TABLE online_orders ADD COLUMN rental_start_date DATE")
        if not has_column("online_orders", "rental_end_date"):
            statements.append("ALTER TABLE online_orders ADD COLUMN rental_end_date DATE")
        if not has_column("items", "image_url"):
            statements.append("ALTER TABLE items ADD COLUMN image_url TEXT")

        for stmt in statements:
            conn.execute(text(stmt))
