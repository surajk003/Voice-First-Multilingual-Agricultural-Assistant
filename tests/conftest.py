import pytest

from agri_assistant.config import Settings
from agri_assistant.pipeline import Pipeline


@pytest.fixture(scope="session")
def pipe():
    return Pipeline(Settings(database_url="sqlite:///:memory:", allowed_approval=("approved", "sample")))


@pytest.fixture
def strict_pipe():
    """Production-like: only 'approved' content is retrievable (sample docs are invisible)."""
    return Pipeline(Settings(database_url="sqlite:///:memory:", allowed_approval=("approved",)))
