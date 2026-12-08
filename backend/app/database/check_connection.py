"""Check that DATABASE_URL works: python -m app.database.check_connection"""

from sqlalchemy import text

from app.database.connection import engine


def main() -> None:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        print(f"Database connected successfully ({engine.dialect.name}).")
    except Exception as error:
        print("Database connection failed!")
        print(error)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
