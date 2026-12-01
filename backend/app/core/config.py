import os
from pathlib import Path
from typing import List
from pydantic import ConfigDict
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "LogCluster — Universal Log Pattern Grouping & Enterprise Incident Intelligence"
    VERSION: str = "6.1.0"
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
    MAX_UPLOAD_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB
    ALLOWED_EXTENSIONS: List[str] = [".log", ".txt", ".json", ".jsonl", ".csv"]
    
    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000"
    ]
    
    # ML Defaults
    DEFAULT_TFIDF_MAX_FEATURES: int = 1000
    DEFAULT_KMEANS_CLUSTERS: int = 5
    DEFAULT_DBSCAN_EPS: float = 0.35
    DEFAULT_DBSCAN_MIN_SAMPLES: int = 3
    DEFAULT_ISOLATION_CONTAMINATION: float = 0.05
    DEFAULT_LOF_NEIGHBORS: int = 20
    
    model_config = ConfigDict(env_file=".env", extra="ignore")

settings = Settings()

# Ensure required directories exist safely
for directory in [settings.UPLOAD_DIR, settings.PROCESSED_DIR, settings.SAMPLE_DIR, settings.REPORTS_DIR, settings.MODELS_DIR]:
    os.makedirs(directory, exist_ok=True)
