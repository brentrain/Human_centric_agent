from hashlib import sha256

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from .connectors import Basket, Connector
from .planner import Status
from .storage import Plan, record, write


class Denied(Exception):
    """The requested transition is not authorized."""


def revision(plan: Plan) -> str:
    basket = Basket.model_validate(plan.basket)
    return sha256(f"{plan.id}:{plan.action_id}:{basket.model_dump_json()}".encode()).hexdigest()


def find_action(session: Session, action_id: str) -> Plan:
    plan = session.scalar(select(Plan).where(Plan.action_id == action_id))
    if plan is None:
        raise LookupError("Unknown action")
    return plan


class PermissionEngine:
    def __init__(self, engine: Engine, connector: Connector):
        self.engine = engine
        self.connector = connector

    def decide(self, action_id: str, approve: bool, reviewed: str | None = None) -> Plan:
        with write(self.engine) as session:
            plan = find_action(session, action_id)
            if not approve and plan.status in (Status.WAITING, Status.APPROVED):
                plan.status = Status.REJECTED
                plan.approval = None
                record(session, "denied", plan, "Rejected by user")
                return plan
            if approve and plan.status == Status.WAITING and reviewed == revision(plan):
                plan.approval = reviewed
                plan.status = Status.APPROVED
                record(session, "approved", plan)
                return plan
            record(session, "denied", plan, "Invalid state or outdated review")
        raise Denied("Action cannot be decided in this state or the review is stale")

    def execute(self, action_id: str) -> Plan:
        with write(self.engine) as session:
            plan = find_action(session, action_id)
            if plan.status == Status.COMPLETED and plan.receipt:
                return plan
            allowed = plan.status == Status.APPROVED and plan.approval == revision(plan)
            if not allowed:
                if plan.status == Status.APPROVED:
                    # A changed proposal permanently invalidates the previous grant.
                    plan.approval = None
                    plan.status = Status.WAITING
                record(session, "denied", plan, "No matching unused approval")
            else:
                basket = Basket.model_validate(plan.basket)
                plan.approval = None
                plan.status = Status.EXECUTING
                record(session, "execution_started", plan)
        if not allowed:
            raise Denied("No matching unused approval")

        # The claim is durable before dispatch. An interrupted call is never retried.
        try:
            receipt = self.connector.execute(action_id, basket)
            if not receipt:
                raise ValueError("Missing receipt")
        except Exception as exc:
            with write(self.engine) as session:
                plan = find_action(session, action_id)
                plan.status = Status.UNCERTAIN
                record(session, "error", plan, type(exc).__name__)
                return plan

        with write(self.engine) as session:
            plan = find_action(session, action_id)
            plan.status = Status.COMPLETED
            plan.receipt = receipt
            record(session, "executed", plan, receipt)
            return plan
