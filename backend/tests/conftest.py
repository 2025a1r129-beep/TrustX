"""Shared pytest fixtures for TRUSTX AI backend & ML test suite."""

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def ensure_schema():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc
