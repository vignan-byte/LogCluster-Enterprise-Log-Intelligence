import logging
import random
import time
from typing import Callable, TypeVar
from sqlalchemy.exc import OperationalError

logger = logging.getLogger("app.db.retry")

T = TypeVar("T")


def is_sqlite_lock_error(exc: BaseException) -> bool:
    """Return True if the exception represents a transient SQLite lock/busy error."""
    if not isinstance(exc, OperationalError):
        return False
    msg = str(exc).lower()
    return "database is locked" in msg or "database table is locked" in msg or "busy" in msg


def run_with_sqlite_retry(
    operation: Callable[[], T],
    max_attempts: int = 4,
    base_delay_sec: float = 0.05,
    op_name: str = "sqlite_write",
    on_retry: Callable[[], None] | None = None,
) -> T:
    """
    Executes a short, idempotent SQLite operation with bounded exponential backoff
    and jitter on genuine transient lock contention. Never swallows persistent errors.
    """
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except OperationalError as exc:
            last_exc = exc
            if not is_sqlite_lock_error(exc) or attempt >= max_attempts:
                raise
            if on_retry is not None:
                try:
                    on_retry()
                except Exception:
                    pass
            delay = base_delay_sec * (2 ** (attempt - 1)) + random.uniform(0.0, 0.03)
            logger.warning(
                f"Transient SQLite lock during {op_name} (attempt {attempt}/{max_attempts}); "
                f"retrying in {delay:.3f}s"
            )
            time.sleep(delay)
    raise last_exc  # pragma: no cover
