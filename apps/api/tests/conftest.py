import os

import pytest

os.environ["APP_ENV"] = "test"
os.environ["ALLOW_PRIVATE_WEBHOOKS"] = "false"

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
if TEST_DATABASE_URL:
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL


@pytest.fixture(scope="session")
def database():
    """An empty database with the real tables. Set TEST_DATABASE_URL to run these tests."""
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    from app.db import SessionFactory, engine

    assert "test" in engine.url.database, "These tests empty the database they run on"
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    return SessionFactory


@pytest.fixture
def hotel(database):
    from tests.hotel import Hotel

    return Hotel(database)
