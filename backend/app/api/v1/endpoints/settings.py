from fastapi import APIRouter
from app.core.config import settings
from app.core.release import get_release_manifest

router = APIRouter()

@router.get("")
def get_system_settings():
    manifest = get_release_manifest()
    return {
        "project_name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024),
        "allowed_extensions": settings.ALLOWED_EXTENSIONS,
        "capability_flags": manifest["capability_flags"],
        "ml_defaults": {
            "tfidf_max_features": settings.DEFAULT_TFIDF_MAX_FEATURES,
            "kmeans_clusters": settings.DEFAULT_KMEANS_CLUSTERS,
            "dbscan_eps": settings.DEFAULT_DBSCAN_EPS,
            "dbscan_min_samples": settings.DEFAULT_DBSCAN_MIN_SAMPLES,
            "isolation_contamination": settings.DEFAULT_ISOLATION_CONTAMINATION,
            "lof_neighbors": settings.DEFAULT_LOF_NEIGHBORS
        },
        "cors_origins": settings.CORS_ORIGINS
    }
