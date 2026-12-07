import atexit
import os
import threading

from dotenv import load_dotenv
from psycopg_pool import ConnectionPool


load_dotenv()

# Opening a new TLS connection to the cloud database costs ~0.5s, and a
# chat request makes several queries. A small pool keeps connections open
# and reuses them.
_pool: ConnectionPool | None = None
_pool_lock = threading.Lock()


def _get_pool() -> ConnectionPool:
    global _pool

    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ConnectionPool(
                    conninfo=os.environ["DATABASE_URL"],
                    min_size=1,
                    max_size=int(os.getenv("DB_POOL_MAX_SIZE", "5")),
                    # Close connections idle for 5 minutes; cloud databases
                    # drop long-idle connections anyway.
                    max_idle=300,
                    # Verify a pooled connection is still alive before use.
                    check=ConnectionPool.check_connection,
                    open=True,
                )
                atexit.register(_pool.close)

    return _pool


def get_connection():
    """Borrow a pooled connection; use as `with get_connection() as conn:`.

    The connection is returned to the pool when the block exits
    (committed on success, rolled back on error).
    """

    return _get_pool().connection()
