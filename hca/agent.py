from uuid import uuid4

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from .connectors import price
from .memory import Memory
from .planner import Draft, Status
from .providers import Provider
from .storage import Plan, record, write


class PlanningError(Exception):
    pass


class Agent:
    def __init__(self, engine: Engine, provider: Provider):
        self.engine = engine
        self.provider = provider
        self.memory = Memory(engine)

    def submit(self, objective: str) -> Plan:
        preferences = self.memory.read()
        try:
            result = self.provider.plan(objective, preferences)
            draft = Draft.model_validate(result.model_dump())
            basket = price(draft.groceries) if draft.groceries else None
        except Exception as exc:
            with write(self.engine) as session:
                record(session, "error", detail=f"Planning: {type(exc).__name__}")
            raise PlanningError("Could not produce a valid plan") from exc

        plan = Plan(
            id=str(uuid4()), objective=objective, draft=draft.model_dump(),
            action_id=str(uuid4()) if basket else None,
            basket=basket.model_dump(mode="json") if basket else None,
            status=Status.WAITING if basket else None,
        )
        with write(self.engine) as session:
            session.add(plan)
            record(session, "planned", plan)
            if basket:
                record(session, "proposed", plan)
        return plan

    def get(self, plan_id: str) -> Plan:
        with Session(self.engine) as session:
            plan = session.get(Plan, plan_id)
            if plan is None:
                raise LookupError("Unknown plan")
            return plan

    def list(self) -> list[Plan]:
        with Session(self.engine) as session:
            return list(session.scalars(select(Plan).order_by(Plan.id)))
