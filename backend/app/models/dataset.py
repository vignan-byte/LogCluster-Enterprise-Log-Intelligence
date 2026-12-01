import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, Text, Boolean
import enum
from app.db.session import Base

class DatasetStatus(str, enum.Enum):
    PENDING = "PENDING"
    PARSING = "PARSING"
    READY = "READY"
    ERROR = "ERROR"

class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(1024), nullable=False)
    file_size_bytes = Column(Integer, default=0)
    format_type = Column(String(50), default="auto")  # json, csv, log, syslog, etc.
    owner_id = Column(String(36), nullable=True, index=True)
    is_public_demo = Column(Boolean, default=False, nullable=False)
    
    total_lines = Column(Integer, default=0)
    parsed_count = Column(Integer, default=0)
    malformed_count = Column(Integer, default=0)
    duplicate_count = Column(Integer, default=0)
    
    status = Column(String(50), default=DatasetStatus.PENDING.value)
    error_message = Column(Text, nullable=True)
    parsing_metadata = Column(Text, nullable=True)  # JSON string of parser stats
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
