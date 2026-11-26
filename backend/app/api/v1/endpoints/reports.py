from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.report_service import ReportService

router = APIRouter()

@router.get("/{dataset_id}/json")
def get_json_report(dataset_id: str, db: Session = Depends(get_db)):
    try:
        return ReportService.generate_json_report(db, dataset_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate JSON report: {str(e)}")

@router.get("/{dataset_id}/csv")
def get_csv_report(dataset_id: str, db: Session = Depends(get_db)):
    try:
        csv_content = ReportService.generate_csv_export(db, dataset_id)
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=logcluster_{dataset_id}_export.csv"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate CSV export: {str(e)}")

@router.get("/{dataset_id}/pdf")
def get_pdf_report(dataset_id: str, db: Session = Depends(get_db)):
    try:
        pdf_bytes = ReportService.generate_pdf_report(db, dataset_id)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=logcluster_{dataset_id}_report.pdf"}
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate PDF report: {str(e)}")
