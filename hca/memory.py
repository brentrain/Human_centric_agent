from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from .storage import Preference, write


class Memory:
    def __init__(self, engine: Engine):
        self.engine = engine

    def read(self) -> dict[str, str]:
        with Session(self.engine) as session:
            return {p.key: p.value for p in session.scalars(select(Preference))}

    def set(self, key: str, value: str) -> None:
        with write(self.engine) as session:
            session.merge(Preference(key=key, value=value))

    def delete(self, key: str) -> bool:
        with write(self.engine) as session:
            pref = session.get(Preference, key)
            if pref is None:
                return False
            session.delete(pref)
            return True
