from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.settings import settings

DATABASE_URL = settings.database_url
engine = create_engine(DATABASE_URL, echo=True)


@event.listens_for(Engine, "connect")
def enable_foreign_keys(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


class Base(DeclarativeBase):
    pass


def get_db():
    db = Session(engine)
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]
