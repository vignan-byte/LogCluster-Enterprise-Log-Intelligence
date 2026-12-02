import os
import secrets
from pathlib import Path
from typing import List
from pydantic import ConfigDict
from pydantic_settings import BaseSettings

_EPHEMERAL_SECRET = secrets.token_urlsafe(32)


class Settings(BaseSettings):
    PROJECT_NAME: str = "LogCluster — Universal Log Pattern Grouping & Enterprise Incident Intelligence"
    VERSION: str = "6.2.0"
    API_V1_STR: str = "/api/v1"
    
    # Base directories
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    DATA_DIR: Path = BASE_DIR.parent / "data"
    UPLOAD_DIR: Path = DATA_DIR / "raw"
    PROCESSED_DIR: Path = DATA_DIR / "processed"
    SAMPLE_DIR: Path = DATA_DIR / "samples"
    REPORTS_DIR: Path = BASE_DIR.parent / "reports"
    MODELS_DIR: Path = BASE_DIR.parent / "models"
    
    # SQLite Database URL
    DATABASE_URL: str = f"sqlite:///{BASE_DIR}/logcluster.db"
    
    # Upload limits
    MAX_UPLOAD_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB (overridden to 5 MB in render.yaml)
    ALLOWED_EXTENSIONS: List[str] = [".log", ".txt", ".json", ".jsonl", ".csv"]
    
    # Security & Auth (never hardcode production secrets)
    LOGCLUSTER_SECRET_KEY: str = ""
    LOGCLUSTER_DEMO_MODE: bool = True
    LOGCLUSTER_INGEST_API_KEYS: str = ""
    LOGCLUSTER_ADMIN_EMAIL: str = ""
    LOGCLUSTER_ADMIN_PASSWORD: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    AUTH_COOKIE_NAME: str = "lc_session"
    CSRF_COOKIE_NAME: str = "lc_csrf"
    RATE_LIMIT_ENABLED: bool = True

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "https://logcluster-enterprise-sn9u.onrender.com",
    ]
    
    # ML Defaults
    DEFAULT_TFIDF_MAX_FEATURES: int = 1000
    DEFAULT_KMEANS_CLUSTERS: int = 5
    DEFAULT_DBSCAN_EPS: float = 0.35
    DEFAULT_DBSCAN_MIN_SAMPLES: int = 3
    DEFAULT_ISOLATION_CONTAMINATION: float = 0.05
    DEFAULT_LOF_NEIGHBORS: int = 20
    
    model_config = ConfigDict(env_file=".env", extra="ignore")

    def get_signing_secret(self) -> str:
        secret = (
            self.LOGCLUSTER_SECRET_KEY
            or os.getenv("LOGCLUSTER_SECRET_KEY")
            or os.getenv("LOGCLUSTER_JWT_SECRET")
            or ""
        ).strip()
        return secret if len(secret) >= 16 else _EPHEMERAL_SECRET

    def get_ingest_api_keys(self) -> List[str]:
        raw = self.LOGCLUSTER_INGEST_API_KEYS or os.getenv("LOGCLUSTER_INGEST_API_KEYS") or ""
        return [k.strip() for k in raw.split(",") if k.strip()]


settings = Settings()

# Ensure required directories exist safely
for directory in [settings.UPLOAD_DIR, settings.PROCESSED_DIR, settings.SAMPLE_DIR, settings.REPORTS_DIR, settings.MODELS_DIR]:
    os.makedirs(directory, exist_ok=True)
