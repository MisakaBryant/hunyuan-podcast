from sqlalchemy import Column, Integer, Boolean, JSON, TEXT, String

from core.database import Base


class Task(Base):
    __tablename__ = "tasks"
    id = Column(String, primary_key=True)
    done = Column(Boolean)
    prompt = Column(JSON)
    text = Column(TEXT)
    speech = Column(String)