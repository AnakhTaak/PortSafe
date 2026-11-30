import logging
from collections.abc import Generator
from contextlib import contextmanager
from typing import TypeAlias

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)
SessionFactory: TypeAlias = sessionmaker[Session]


def create_database_engine(database_url: str) -> Engine:
    return create_engine(database_url, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> SessionFactory:
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope(session_factory: SessionFactory) -> Generator[Session, None, None]:
    with session_factory() as session:
        try:
            with session.begin():
                yield session
        except Exception:
            session.rollback()
            raise


def database_is_healthy(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.warning("Database health check failed")
        return False
    return True
