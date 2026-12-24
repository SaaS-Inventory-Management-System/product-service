import os
import subprocess
import sys

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.infrastructure.repositories.postgres import (
    PostgresCategoryRepository,
)


load_dotenv()


@pytest.fixture(scope="session")
def db_engine():

    test_url = os.environ.get("TEST_DATABASE_URL")
    dev_url = os.environ.get("DATABASE_URL")

    if not test_url:
        pytest.fail("TEST_DATABASE_URL is not configured.")

    parsed_test_url = make_url(test_url)

    # Safety: never run these tests against the development database.
    if parsed_test_url.database != "product_test_db":
        pytest.fail(
            "Integration tests must use product_test_db! "
            f"Configured database: {parsed_test_url.database}"
        )

    if dev_url and parsed_test_url == make_url(dev_url):
        pytest.fail(
            "TEST_DATABASE_URL must be different from DATABASE_URL."
        )

    engine = create_engine(
        test_url,
        pool_pre_ping=True,
    )

    if engine.dialect.name != "postgresql":
        engine.dispose()
        pytest.fail("Integration tests require PostgreSQL.")

    try:
        # Verify the actual database before allowing any tests.
        with engine.connect() as connection:
            actual_database = connection.scalar(
                text("SELECT current_database()")
            )

        if actual_database != "product_test_db":
            pytest.fail(
                f"Connected to unexpected database: {actual_database}"
            )

        # Apply migrations only after verifying the actual test database.
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env={**os.environ, "DATABASE_URL": test_url},
            check=True,
        )

        # Verify that migrations created the required tables.
        inspector = inspect(engine)

        required_tables = {
            "categories",
            "articles",
            "alembic_version",
        }

        missing_tables = required_tables - set(
            inspector.get_table_names()
        )

        if missing_tables:
            pytest.fail(
                f"Missing tables in test database: {missing_tables}. "
                "Check the Alembic migrations."
            )

        yield engine

    finally:
        engine.dispose()


@pytest.fixture
def db_session(db_engine):

    connection = db_engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        autoflush=False,
        expire_on_commit=False,
    )

    try:
        yield session

    finally:
        session.close()

        if transaction.is_active:
            transaction.rollback()

        connection.close()


@pytest.fixture
def category_repository(db_session):

    return PostgresCategoryRepository(db_session)
