"""Shared fixtures. Database tests run against the Podman test database (agriflow_test)."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from agriflow.api.deps import db_session
from agriflow.api.main import create_app
from agriflow.db import models  # noqa: F401  (registers tables)
from agriflow.db.aggregates import (
    ADD_SOIL_MOISTURE_DAILY_POLICY_SQL,
    CREATE_SOIL_MOISTURE_DAILY_SQL,
    DROP_SOIL_MOISTURE_DAILY_SQL,
)
from agriflow.db.base import Base

TEST_DATABASE_URL = os.getenv(
    "AGRIFLOW_TEST_DATABASE_URL",
    "postgresql+psycopg://agriflow:agriflow@127.0.0.1:5433/agriflow_test",
)


@pytest.fixture(scope="session")
def engine() -> Engine:
    eng = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        with eng.connect() as conn:
            conn.execute(text("select 1"))
    except OperationalError as exc:  # pragma: no cover - only when Podman is down
        pytest.skip(f"Podman PostgreSQL not reachable at {TEST_DATABASE_URL}: {exc}")
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    # Match the migrations: the reading tables are TimescaleDB hypertables, so continuous
    # aggregates can be built on them in tests too.
    with eng.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))
        for table in (
            "soil_moisture_readings",
            "soil_temperature_readings",
            "weather_readings",
            "irrigation_events",
        ):
            conn.execute(
                text(
                    f"SELECT create_hypertable('{table}', 'observed_at', "
                    "chunk_time_interval => INTERVAL '7 days', if_not_exists => TRUE)"
                )
            )
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture()
def session(engine: Engine) -> Session:
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    db = factory()
    try:
        yield db
    finally:
        db.rollback()
        # Clean all rows so each test starts empty
        db.execute(text("TRUNCATE crops, fields, farms, knowledge_chunks, soil_moisture_readings, soil_temperature_readings, weather_readings, irrigation_events CASCADE"))
        db.commit()
        db.close()


@pytest.fixture()
def client(session: Session):
    """FastAPI test client wired to the test database session."""
    def use_test_session():
        yield session

    app = create_app()
    app.dependency_overrides[db_session] = use_test_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def daily_view(session, engine):
    """Create the soil_moisture_daily continuous aggregate for one test, then drop it.

    Continuous aggregates cannot be created or refreshed inside a transaction block, so these
    statements run on an autocommit connection. The view is dropped after the test so that
    Base.metadata.drop_all (used by the engine fixture) can still drop soil_moisture_readings.
    The test session is rolled back first: an open transaction holds a lock on the view.
    """
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text(DROP_SOIL_MOISTURE_DAILY_SQL))
        conn.execute(text(CREATE_SOIL_MOISTURE_DAILY_SQL))
        conn.execute(text(ADD_SOIL_MOISTURE_DAILY_POLICY_SQL))
    yield
    session.rollback()
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text(DROP_SOIL_MOISTURE_DAILY_SQL))
