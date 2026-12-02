from pathlib import Path

import pytest

from agri_assistant.config import Settings
from agri_assistant.pipeline import Pipeline

SAMPLE = [Path(__file__).resolve().parents[1] / "data" / "sample"]


@pytest.fixture(scope="session")
def pipe():
    """Unit tests run on the tiny placeholder KB (never the real one): sample content explicitly allowed."""
    return Pipeline(Settings(database_url="sqlite:///:memory:", allowed_approval=("approved", "sample")), kb_dirs=SAMPLE)


@pytest.fixture
def strict_pipe():
    """Production-like: only 'approved' content is retrievable (sample docs are invisible)."""
    return Pipeline(Settings(database_url="sqlite:///:memory:", allowed_approval=("approved",)), kb_dirs=SAMPLE)
