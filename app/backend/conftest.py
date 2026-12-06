import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture(scope="session")
def client():
    """One client for all tests: the connection pool of the application cannot be opened twice."""
    with TestClient(app) as test_client:
        yield test_client
