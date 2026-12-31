from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import JSON, URL, Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class Preference(Base):
    __tablename__ = "preferences"
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str]


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[str] = mapped_column(primary_key=True)
    objective: Mapped[str]
    draft: Mapped[dict] = mapped_column(JSON)
    action_id: Mapped[str | None] = mapped_column(unique=True)
    basket: Mapped[dict | None] = mapped_column(JSON)
    status: Mapped[str | None]
    approval: Mapped[str | None]
    receipt: Mapped[str | None]


class Event(Base):
    __tablename__ = "activity"
    id: Mapped[int] = mapped_column(primary_key=True)
    timestamp: Mapped[str] = mapped_column(default=lambda: datetime.now(timezone.utc).isoformat())
    kind: Mapped[str]
    plan_id: Mapped[str | None]
    action_id: Mapped[str | None]
    detail: Mapped[str | None]


def database(path: Path) -> Engine:
    engine = create_engine(URL.create("sqlite", database=str(path)))
    Base.metadata.create_all(engine)
    return engine


@contextmanager
def write(engine: Engine) -> Iterator[Session]:
    # Serialize read/modify/write decisions across processes, even on SQLite's
    # legacy transaction mode. Never hold this lock during connector calls.
    with Session(engine, expire_on_commit=False) as session, session.begin():
        session.execute(text("BEGIN IMMEDIATE"))
        yield session


def record(session: Session, kind: str, plan: Plan | None = None,
           detail: str | None = None) -> None:
    session.add(Event(kind=kind, plan_id=plan.id if plan else None,
                      action_id=plan.action_id if plan else None, detail=detail))
