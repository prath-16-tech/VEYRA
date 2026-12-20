"""Shared fixtures for VEYRA Medical Intelligence tests."""

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_services
from app.main import create_app


@pytest.fixture(scope="session")
def services():
    return get_services()


@pytest.fixture(scope="session")
def client():
    app = create_app()
    return TestClient(app)
