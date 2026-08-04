from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime
from db.models.base import Base


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(String, unique=True, index=True)
    user_id = Column(String(36), nullable=True)
    image_path = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    location = Column(String, nullable=True)
    caption = Column(Text, nullable=True)
    category = Column(String, nullable=True)
    severity = Column(String, nullable=True)
    department = Column(String, nullable=True)
    summary = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=True)
    status = Column(String, default="Submitted")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class ComplaintStatusLog(Base):
    __tablename__ = "complaint_status_logs"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, nullable=False)
    status = Column(String, nullable=False)
    remarks = Column(Text, nullable=True)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
