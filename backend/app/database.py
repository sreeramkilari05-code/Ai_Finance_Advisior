from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_schema() -> None:
    """Small SQLite-safe forward migration for the prototype database."""
    if not settings.database_url.startswith("sqlite"):
        return
    wanted = {
        "original_amount": "FLOAT NOT NULL DEFAULT 0",
        "transaction_type": "VARCHAR(20) NOT NULL DEFAULT 'Expense'",
        "transaction_at": "DATETIME",
        "import_hash": "VARCHAR(64)",
        "merchant": "VARCHAR(200) NOT NULL DEFAULT ''",
        "payment_method": "VARCHAR(80) NOT NULL DEFAULT ''",
        "reference_number": "VARCHAR(160) NOT NULL DEFAULT ''",
        "ai_explanation": "VARCHAR(500) NOT NULL DEFAULT ''",
        "notes": "VARCHAR(1000) NOT NULL DEFAULT ''",
    }
    existing = {column["name"] for column in inspect(engine).get_columns("transactions")} if inspect(engine).has_table("transactions") else set()
    with engine.begin() as connection:
        for name, definition in wanted.items():
            if name not in existing:
                connection.execute(text(f"ALTER TABLE transactions ADD COLUMN {name} {definition}"))
        connection.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_transaction_import_hash ON transactions (import_hash)"))


def repair_legacy_transaction_signs() -> None:
    """Repair records created by the pre-normalization importer once at startup."""
    if not inspect(engine).has_table("transactions"):
        return
    from .models import Transaction
    from .services.csv_import import _transaction_type
    with SessionLocal() as db:
        items = db.query(Transaction).all()
        changed = False
        for item in items:
            inferred_type = _transaction_type(item.description, item.amount)
            if inferred_type in {"Expense", "Investment"} and item.amount > 0:
                item.amount = -item.amount
                item.transaction_type = inferred_type
                if not item.original_amount:
                    item.original_amount = abs(item.amount)
                changed = True
            elif inferred_type == "Income" and item.amount < 0:
                item.amount = abs(item.amount)
                item.transaction_type = "Income"
                changed = True
        if changed:
            db.commit()
