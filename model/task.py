from datetime import datetime
from sqlalchemy import Column, Boolean, JSON, TEXT, DateTime, String

from core.database import Base


class Task(Base):
    __tablename__ = "tasks"
    id = Column(String, primary_key=True)
    done = Column(Boolean)
    prompt = Column(JSON)
    text = Column(TEXT)
    speech = Column(String)
    created_at = Column(DateTime, default=datetime.now(datetime.timezone.utc))