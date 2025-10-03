from contextlib import contextmanager

from sqlalchemy import create_engine, Column, Integer, Boolean, JSON, TEXT, String
from sqlalchemy.orm import scoped_session, sessionmaker, declarative_base

engine = create_engine("sqlite:///podcast.db", future=True)
db_session = scoped_session(sessionmaker(bind=engine))
Base = declarative_base()


@contextmanager
def get_database_session():
    """使用上下文管理资源关闭"""
    _session = db_session()
    try:
        yield _session
        _session.commit()
    except Exception as e:
        _session.rollback()
        raise e


class Task(Base):
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True)
    done = Column(Boolean)
    param = Column(JSON)
    text = Column(TEXT)
    speech = Column(String)