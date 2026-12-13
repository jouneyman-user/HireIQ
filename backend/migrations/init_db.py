import os

from sqlalchemy import inspect, text

from app.database import Base, engine
import app.main  # noqa: F401 — triggers model imports so Base knows about all tables

# Columns added after a table's first release, migrated onto existing DBs
# idempotently so `make migrate` never loses data (#40).
_MISSING_COLUMN_MIGRATIONS = {
    "resumes": {"extracted_text": "TEXT"},
}


def add_missing_columns(bind) -> list:
    """Add columns introduced after release, if missing. Idempotent.

    Returns the names of columns actually added.
    """
    inspector = inspect(bind)
    added = []
    for table, columns in _MISSING_COLUMN_MIGRATIONS.items():
        if table not in inspector.get_table_names():
            continue
        existing = {col["name"] for col in inspector.get_columns(table)}
        with bind.begin() as conn:
            for name, ddl_type in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl_type}"))
                    added.append(name)
    return added


if __name__ == "__main__":
    os.makedirs("uploads/resumes", exist_ok=True)
    Base.metadata.create_all(bind=engine)
    add_missing_columns(engine)
    print("Database initialised.")