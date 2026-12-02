from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import (
    assert_dataset_read_access,
    assert_dataset_write_access,
    get_current_user,
    get_optional_user,
)
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.experiment import MLExperiment
from app.models.user import UserAccount
from app.schemas.experiment import (
    ComparisonMatrixResponse,
    ExperimentResponse,
    ActivateExperimentResponse
)
from app.services.ml_service import MLService

router = APIRouter()

@router.get("/{dataset_id}/matrix", response_model=ComparisonMatrixResponse)
def get_experiment_matrix(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(ds, user)
    return MLService.get_comparison_matrix(db, dataset_id)

@router.get("/{dataset_id}/list", response_model=List[ExperimentResponse])
def list_experiments(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(ds, user)
    experiments = db.query(MLExperiment)\
        .filter(MLExperiment.dataset_id == dataset_id)\
        .order_by(MLExperiment.created_at.desc())\
        .all()
    return experiments

@router.get("/{dataset_id}/active", response_model=List[ExperimentResponse])
def get_active_experiments(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(ds, user)
    experiments = db.query(MLExperiment)\
        .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.is_active == True)\
        .all()
    return experiments

@router.post("/{dataset_id}/activate/{experiment_id}", response_model=ActivateExperimentResponse)
def activate_experiment(
    dataset_id: str,
    experiment_id: str,
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_write_access(ds, user)
    try:
        return MLService.activate_experiment(db, dataset_id, experiment_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to activate experiment: {str(e)}")


@router.post("/benchmark-validation")
def run_benchmark_validation(
    algorithm: str = "isolation_forest",
    n_samples: int = 1000,
    anomaly_ratio: float = 0.05,
    feature_type: str = "tfidf",
    seed: int = 42,
    _user: UserAccount = Depends(get_current_user),
):
    """
    Executes leak-free supervised anomaly benchmark against synthetic ground-truth corpus.
    Computes Precision, Recall, F1, ROC-AUC, PR-AUC, and FPR.
    """
    if _user.role not in ("ANALYST", "ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if n_samples < 50 or n_samples > 5000:
        raise HTTPException(status_code=400, detail="n_samples must be between 50 and 5000")
    from app.ml.evaluation.supervised_benchmarks import run_supervised_anomaly_benchmark
    try:
        return run_supervised_anomaly_benchmark(
            algorithm=algorithm,
            n_samples=n_samples,
            anomaly_ratio=anomaly_ratio,
            feature_type=feature_type,
            seed=seed
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Benchmark validation failed: {str(exc)}")
