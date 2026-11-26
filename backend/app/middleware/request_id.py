import uuid
import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("app.api")


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Enterprise request tracking middleware:
    - Generates or propagates X-Request-ID
    - Measures end-to-end request latency (X-Process-Time-Ms)
    - Emits structured access logs with request_id
    """
    async def dispatch(self, request: Request, call_next):
        # 1. Extract or generate Request ID
        request_id = request.headers.get("X-Request-ID")
        if not request_id or len(request_id) > 128:
            request_id = str(uuid.uuid4())

        request.state.request_id = request_id
        start_time = time.perf_counter()

        # 2. Process request through pipeline
        try:
            response: Response = await call_next(request)
        except Exception:
            raise

        process_time_ms = (time.perf_counter() - start_time) * 1000.0

        # 3. Inject tracing headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = f"{process_time_ms:.2f}"

        # 4. Structured access log
        client_ip = request.client.host if request.client else "unknown"
        logger.info(
            f"method={request.method} path={request.url.path} "
            f"status={response.status_code} duration_ms={process_time_ms:.2f} "
            f"client={client_ip} request_id={request_id}"
        )

        return response
