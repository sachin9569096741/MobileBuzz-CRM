
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL not found in .env")

try:
    print("Connecting to Neon...")

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 15}
    )

    with engine.connect() as connection:
        result = connection.execute(
            text("""
                SELECT
                    version(),
                    current_database(),
                    current_user
            """)
        ).fetchone()

        print("\nCONNECTION SUCCESSFUL!")
        print("Database:", result[1])
        print("User:", result[2])
        print("PostgreSQL:", result[0].split(",")[0])

        connection.execute(text("SELECT 1"))
        print("SQL query test: PASSED")

    engine.dispose()

except Exception as error:
    print("\nCONNECTION FAILED!")
    print(type(error).__name__, str(error))
