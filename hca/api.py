from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path as PathParameter, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .agent import Agent, PlanningError
from .connectors import Basket, Connector, GrocerySimulator
from .permissions import Denied, PermissionEngine, revision
from .planner import Draft, Status, TaskView, task_views
from .providers import MockProvider, Provider
from .storage import Event, Plan, database


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Objective(Input):
    objective: str = Field(min_length=1, max_length=2000)


class PreferenceValue(Input):
    value: str = Field(min_length=1, max_length=500)


class Approval(Input):
    revision: str = Field(pattern=r"^[a-f0-9]{64}$")


class ActionView(BaseModel):
    id: str
    revision: str
    basket: Basket
    status: Status
    receipt: str | None


class PlanView(BaseModel):
    id: str
    objective: str
    tasks: list[TaskView]
    action: ActionView | None


class Activity(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    timestamp: str
    kind: str
    plan_id: str | None
    action_id: str | None
    detail: str | None


def view(plan: Plan) -> PlanView:
    state = Status(plan.status) if plan.status else None
    action = None
    if plan.action_id and state:
        action = ActionView(id=plan.action_id, revision=revision(plan),
                            basket=Basket.model_validate(plan.basket),
                            status=state, receipt=plan.receipt)
    return PlanView(id=plan.id, objective=plan.objective, action=action,
                    tasks=task_views(Draft.model_validate(plan.draft), state))


def create_app(path: Path = Path("hca.sqlite3"), provider: Provider | None = None,
               connector: Connector | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = database(path)
        app.state.agent = Agent(engine, provider or MockProvider())
        app.state.permissions = PermissionEngine(engine, connector or GrocerySimulator())
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="Human Centric Agent", version="0.1.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    @app.exception_handler(Denied)
    async def denied(request: Request, exc: Denied) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(LookupError)
    async def missing(request: Request, exc: LookupError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.exception_handler(PlanningError)
    async def bad_plan(request: Request, exc: PlanningError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.exception_handler(SQLAlchemyError)
    async def storage_failure(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        return JSONResponse({"detail": "Local storage unavailable"}, status_code=503)

    @app.post("/objectives", status_code=201)
    def submit(body: Objective) -> PlanView:
        return view(app.state.agent.submit(body.objective))

    @app.get("/plans")
    def plans() -> list[PlanView]:
        return [view(plan) for plan in app.state.agent.list()]

    @app.get("/plans/{plan_id}")
    def plan_detail(plan_id: str) -> PlanView:
        return view(app.state.agent.get(plan_id))

    @app.post("/actions/{action_id}/approve")
    def approve(action_id: str, body: Approval) -> PlanView:
        return view(app.state.permissions.decide(action_id, True, body.revision))

    @app.post("/actions/{action_id}/reject")
    def reject(action_id: str) -> PlanView:
        return view(app.state.permissions.decide(action_id, False))

    @app.post("/actions/{action_id}/execute")
    def execute(action_id: str) -> PlanView:
        return view(app.state.permissions.execute(action_id))

    @app.get("/preferences")
    def preferences() -> dict[str, str]:
        return app.state.agent.memory.read()

    @app.put("/preferences/{key}", status_code=204)
    def set_preference(key: Annotated[str, PathParameter(pattern=r"^[a-z][a-z0-9_]{0,63}$")],
                       body: PreferenceValue) -> Response:
        app.state.agent.memory.set(key, body.value)
        return Response(status_code=204)

    @app.delete("/preferences/{key}", status_code=204)
    def delete_preference(key: str) -> Response:
        if not app.state.agent.memory.delete(key):
            raise HTTPException(404, "Unknown preference")
        return Response(status_code=204)

    @app.get("/activity")
    def activity(limit: int = Query(100, ge=1, le=500)) -> list[Activity]:
        with Session(app.state.agent.engine) as session:
            events = session.scalars(select(Event).order_by(Event.id.desc()).limit(limit))
            return [Activity.model_validate(event) for event in events]

    return app


app = create_app()
