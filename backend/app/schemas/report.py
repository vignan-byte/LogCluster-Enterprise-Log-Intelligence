from pydantic import BaseModel
from typing import Optional, List, Dict, Any

class ReportExportRequest(BaseModel):
    format: str = "json"  # json, csv, pdf
    include_raw_logs: bool = False
    include_experiments: bool = True
