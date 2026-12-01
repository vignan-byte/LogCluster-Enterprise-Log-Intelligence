import os
import uuid
import socket
import logging
import threading
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.security import ensure_bootstrap_admin
from app.db.session import SessionLocal
from app.db.migrations import run_db_migrations, recover_interrupted_jobs
from app.api.v1.api import api_router
from app.services.dataset_service import DatasetService
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.security import SecurityHeadersMiddleware
from app.middleware.rate_limit import RateLimitMiddleware

logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Run database migrations versioned via Alembic (fails startup on migration error)
    run_db_migrations()

    # 2. Recover interrupted jobs while preserving valid QUEUED durable jobs and live workers
    recover_interrupted_jobs(preserve_queued=True)

    # 3. Seed synthetic demonstration datasets on first startup if empty + optional bootstrap admin
    db = SessionLocal()
    try:
        from app.models.dataset import Dataset
        count = db.query(Dataset).count()
        if count == 0:
            DatasetService.seed_sample_datasets(db)
        ensure_bootstrap_admin(db)
    except Exception as e:
        logger.warning(f"Initial sample seeding notice: {e}")
    finally:
        db.close()

    # 4. Single continuous queue consumer in hosted container mode (never overrides Uvicorn signals)
    worker = None
    worker_thread = None
    if os.getenv("LOGCLUSTER_HOSTED_WORKER") == "1" and not getattr(app.state, "hosted_worker_active", False):
        from app.worker import LogClusterWorker
        worker_id = f"hosted-worker-{socket.gethostname()}-{os.getpid()}"
        worker = LogClusterWorker(worker_id=worker_id, register_signals=False)
        worker.running = True
        worker_thread = threading.Thread(target=worker.run_loop, name="hosted-job-worker", daemon=False)
        app.state.hosted_worker = worker
        app.state.job_worker_thread = worker_thread
        app.state.hosted_worker_active = True
        worker_thread.start()
        logger.info(f"Hosted worker '{worker_id}' started inside FastAPI lifespan.")

    try:
        yield
    finally:
        if worker is not None:
            logger.info("Stopping hosted background worker gracefully...")
            worker.request_stop()
            if worker_thread is not None and worker_thread.is_alive():
                worker_thread.join(timeout=10.0)
                if worker_thread.is_alive():
                    logger.warning("Hosted worker did not stop within 10s shutdown window.")
            app.state.hosted_worker_active = False
            app.state.hosted_worker = None
            app.state.job_worker_thread = None


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Enterprise Observability & Unsupervised Anomaly Detection Platform",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan,
)

# Request ID, Rate Limiting, CORS & Security Headers Middleware
app.add_middleware(RequestIDMiddleware)
app.add_middleware(RateLimitMiddleware)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API v1 router
app.include_router(api_router, prefix=settings.API_V1_STR)


def _get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", str(uuid.uuid4()))


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    request_id = _get_request_id(request)
    code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "UNPROCESSABLE_ENTITY",
        429: "TOO_MANY_REQUESTS",
        500: "INTERNAL_SERVER_ERROR",
        503: "SERVICE_UNAVAILABLE",
    }
    error_code = code_map.get(exc.status_code, f"HTTP_{exc.status_code}")
    msg = exc.detail if isinstance(exc.detail, str) else str(exc.detail)

    return JSONResponse(
        status_code=exc.status_code,
        headers={"X-Request-ID": request_id},
        content={
            "detail": exc.detail,
            "error": {
                "code": error_code,
                "message": msg,
                "request_id": request_id,
                "details": exc.detail if not isinstance(exc.detail, str) else None,
            },
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    request_id = _get_request_id(request)
    errors = exc.errors()
    return JSONResponse(
        status_code=422,
        headers={"X-Request-ID": request_id},
        content={
            "detail": errors,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid request parameters or payload format",
                "request_id": request_id,
                "details": errors,
            },
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = _get_request_id(request)
    logger.error(f"[request_id={request_id}] Unhandled server exception: {exc}", exc_info=True)
    msg = "An internal server error occurred. Please verify input data or consult server logs."
    return JSONResponse(
        status_code=500,
        headers={"X-Request-ID": request_id},
        content={
            "detail": msg,
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": msg,
                "request_id": request_id,
                "details": None,
            },
        },
    )


@app.get("/")
def root():
    return {
        "platform": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs_url": f"{settings.API_V1_STR}/docs",
        "api_v1": settings.API_V1_STR,
    }


# Production React frontend hosting
frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"

if (frontend_dist / "index.html").is_file():
    app.mount(
        "/assets",
        StaticFiles(directory=frontend_dist / "assets"),
        name="frontend_assets",
    )

    @app.middleware("http")
    async def serve_frontend_home(request: Request, call_next):
        if request.method == "GET" and request.url.path == "/":
            return FileResponse(frontend_dist / "index.html")
        return await call_next(request)

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_react_app(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")

        target = (frontend_dist / full_path).resolve()
        if target.is_relative_to(frontend_dist.resolve()) and target.is_file():
            return FileResponse(target)

        return FileResponse(frontend_dist / "index.html")


# Register SecurityHeadersMiddleware last so it wraps all responses including '/' FileResponse
app.add_middleware(SecurityHeadersMiddleware)
