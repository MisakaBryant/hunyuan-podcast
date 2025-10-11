from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker, declarative_base

from core.config import DATABASE_URL

engine = create_engine(DATABASE_URL, future=True)
db_session = scoped_session(sessionmaker(bind=engine))
Base = declarative_base()
Base.metadata.create_all(bind=engine)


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
