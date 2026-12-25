import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DB = BACKEND_DIR / "test_aegis.db"

# Must be set before the app modules are imported.
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["JWT_SECRET"] = "test-only-secret-not-for-production-0123456789"
from cryptography.fernet import Fernet  # noqa: E402

os.environ["VAULT_KEY"] = Fernet.generate_key().decode()

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402

ALEMBIC_CFG = Config(str(BACKEND_DIR / "alembic.ini"))


@pytest.fixture()
def client():
    # Fresh database per test, built by running the real migrations.
    engine.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()
    command.upgrade(ALEMBIC_CFG, "head")
    with TestClient(app) as c:
        yield c
    engine.dispose()
