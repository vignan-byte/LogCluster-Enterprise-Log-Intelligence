import os
import sys
import shutil
import atexit
import tempfile
from pathlib import Path

# Add backend and tests directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
tests_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))
if str(tests_dir) not in sys.path:
    sys.path.insert(0, str(tests_dir))

# Isolate all automated tests from any local development/production SQLite database
_TEST_TMP_DIR = tempfile.mkdtemp(prefix="logcluster_test_db_")
_TEST_DB_PATH = os.path.join(_TEST_TMP_DIR, "logcluster_test.db")
_TEST_DB_URL = f"sqlite:///{_TEST_DB_PATH.replace(os.sep, '/')}"

# Force isolated test databases and disable auto hosted worker during unit test collection
_COMMERCE_DB_PATH = os.path.join(_TEST_TMP_DIR, "nexus_commerce_test.db")
os.environ["DATABASE_URL"] = _TEST_DB_URL
os.environ["NEXUS_COMMERCE_DB_URL"] = f"sqlite:///{_COMMERCE_DB_PATH.replace(os.sep, '/')}"
os.environ.setdefault("LOGCLUSTER_HOSTED_WORKER", "0")
os.environ.setdefault("LOGCLUSTER_INGEST_API_KEYS", "test-ingest-key-v62")

from app.db.migrations import run_db_migrations  # noqa: E402
from app.db.session import engine  # noqa: E402

run_db_migrations(db_url=_TEST_DB_URL)


def _cleanup_test_db():
    try:
        engine.dispose()
    except Exception:
        pass
    try:
        from app.commerce.db import commerce_engine
        commerce_engine.dispose()
    except Exception:
        pass
    shutil.rmtree(_TEST_TMP_DIR, ignore_errors=True)


atexit.register(_cleanup_test_db)
