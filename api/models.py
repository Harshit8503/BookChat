from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime
from .database import Base

class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, index=True)
    
    # We need to track the state of the heavy processing!
    # Statuses: "uploaded", "processing", "ready", "failed"
    status = Column(String, default="uploaded") 
    
    upload_time = Column(DateTime, default=datetime.utcnow)