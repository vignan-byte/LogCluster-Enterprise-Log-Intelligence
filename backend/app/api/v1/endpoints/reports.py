import re
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.security import assert_dataset_read_access, get_optional_user
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.user import UserAccount
from app.services.report_service import ReportService

router = APIRouter()


def _safe_filename_token(val: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", val or "")
    return cleaned[:64] or "dataset"


@router.get("/{dataset_id}/json")
def get_json_report(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(dataset, user)
    try:
        return ReportService.generate_json_report(db, dataset_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate JSON report: {str(e)}")


@router.get("/{dataset_id}/csv")
def get_csv_report(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(dataset, user)
    safe_id = _safe_filename_token(dataset_id)
    try:
        csv_content = ReportService.generate_csv_export(db, dataset_id)
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="logcluster_{safe_id}_export.csv"'},
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate CSV export: {str(e)}")


@router.get("/{dataset_id}/pdf")
def get_pdf_report(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(dataset, user)
    safe_id = _safe_filename_token(dataset_id)
    try:
        pdf_bytes = ReportService.generate_pdf_report(db, dataset_id)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="logcluster_{safe_id}_report.pdf"'},
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate PDF report: {str(e)}")
