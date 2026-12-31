from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from hca.api import create_app
from hca.connectors import Basket
from hca.planner import Draft, Task
from hca.permissions import find_action
from hca.storage import write


class Simulator:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.started = Event()
        self.release = Event()
        self.release.set()
        self.fail = False

    def execute(self, action_id: str, basket: Basket) -> str:
        self.calls.append(action_id)
        self.started.set()
        assert self.release.wait(5)
        if self.fail:
            raise TimeoutError("Private test details")
        return "fictional-receipt"


@pytest.fixture
def simulator() -> Simulator:
    return Simulator()


@pytest.fixture
def client(tmp_path: Path, simulator: Simulator):
    with TestClient(create_app(tmp_path / "test.sqlite3", connector=simulator)) as api:
        yield api


def propose(client: TestClient) -> dict:
    response = client.post("/objectives", json={"objective": "Buy apples, bread and milk"})
    assert response.status_code == 201
    return response.json()


def approve(client: TestClient, action: dict) -> str:
    path = f"/actions/{action['id']}"
    assert client.post(path + "/approve", json={"revision": action["revision"]}).status_code == 200
    return path


def test_grocery_plan_and_receipt(client: TestClient, simulator: Simulator):
    plan = propose(client)
    action = plan["action"]
    assert action["basket"]["total_cents"] == 655
    assert action["status"] == "awaiting_approval"
    assert plan["tasks"][-1]["depends_on"] == ["list", "basket"]
    assert client.get("/plans").json() == [plan]
    path = approve(client, action)
    assert simulator.calls == []
    result = client.post(path + "/execute").json()
    assert result["action"]["receipt"] == "fictional-receipt"
    assert result["tasks"][-1]["status"] == "completed"
    assert client.get("/plans/" + plan["id"]).json() == result
    assert client.post(path + "/execute").json() == result
    assert simulator.calls == [action["id"]]
    events = client.get("/activity").json()
    assert [e["kind"] for e in events] == [
        "executed", "execution_started", "approved", "proposed", "planned"
    ]


def test_default_simulator_and_restart(tmp_path: Path):
    db = tmp_path / "test.sqlite3"
    with TestClient(create_app(db)) as api:
        action = propose(api)["action"]
        path = approve(api, action)
        result = api.post(path + "/execute").json()
        assert result["action"]["receipt"] == "simulated-" + action["id"]
    with TestClient(create_app(db)) as api:
        assert api.post(path + "/execute").json() == result
        assert len(api.get("/activity").json()) == 5


@pytest.mark.parametrize("revoke", [False, True])
def test_denial_and_revocation(client: TestClient, simulator: Simulator, revoke: bool):
    action = propose(client)["action"]
    path = f"/actions/{action['id']}"
    assert client.post(path + "/execute").status_code == 409
    if revoke:
        approve(client, action)
    assert client.post(path + "/reject").json()["action"]["status"] == "rejected"
    assert client.post(path + "/approve", json={"revision": action["revision"]}).status_code == 409
    assert client.post(path + "/execute").status_code == 409
    assert simulator.calls == []
    assert client.get("/activity").json()[0]["kind"] == "denied"


def test_approval_bound_to_exact_action(client: TestClient, simulator: Simulator):
    first, second = propose(client)["action"], propose(client)["action"]
    path = f"/actions/{second['id']}"
    assert client.post(path + "/approve", json={"revision": first["revision"]}).status_code == 409
    approve(client, second)
    with write(client.app.state.agent.engine) as session:
        plan = find_action(session, second["id"])
        plan.basket = {**plan.basket, "total_cents": 800}
    assert client.post(path + "/execute").status_code == 409
    assert simulator.calls == []
    assert client.post(path + "/approve", json={"revision": second["revision"]}).status_code == 409


def test_interrupted_claim_survives_restart(tmp_path: Path, simulator: Simulator):
    class Interrupted(Simulator):
        def execute(self, action_id: str, basket: Basket) -> str:
            raise SystemExit("Simulated process interruption")

    db = tmp_path / "test.sqlite3"
    with TestClient(create_app(db, connector=Interrupted())) as api:
        plan = propose(api)
        path = approve(api, plan["action"])
        with pytest.raises(SystemExit):
            api.app.state.permissions.execute(plan["action"]["id"])
    with TestClient(create_app(db, connector=simulator)) as api:
        assert api.get("/plans/" + plan["id"]).json()["action"]["status"] == "executing"
        assert api.post(path + "/execute").status_code == 409
        assert simulator.calls == []


def test_concurrent_execution(client: TestClient, simulator: Simulator):
    action = propose(client)["action"]
    path = approve(client, action) + "/execute"
    simulator.release.clear()
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(client.post, path)
        try:
            assert simulator.started.wait(5)
            assert client.post(path).status_code == 409
        finally:
            simulator.release.set()
        assert first.result().status_code == 200
    assert simulator.calls == [action["id"]]


def test_timeout_never_retried(client: TestClient, simulator: Simulator):
    simulator.fail = True
    path = approve(client, propose(client)["action"]) + "/execute"
    assert client.post(path).json()["action"]["status"] == "uncertain"
    assert client.post(path).status_code == 409
    assert len(simulator.calls) == 1
    assert client.get("/activity").json()[1]["detail"] == "TimeoutError"


def test_preferences_and_manual_plan(client: TestClient):
    key = "/preferences/grocery_items"
    for value in ("bread", "oats"):
        assert client.put(key, json={"value": value}).status_code == 204
    assert client.get("/preferences").json() == {"grocery_items": "oats"}
    plan = client.post("/objectives", json={"objective": "Plan groceries"}).json()
    assert plan["action"]["basket"]["total_cents"] == 410
    assert client.delete(key).status_code == 204
    assert client.get("/preferences").json() == {}
    assert client.delete(key).status_code == 404
    manual = client.post("/objectives", json={"objective": "Organize my notes"}).json()
    assert manual["action"] is None
    assert manual["tasks"][0]["status"] == "planned"


def test_invalid_inputs(client: TestClient):
    assert client.post("/objectives", json={"objective": "  "}).status_code == 422
    assert client.post("/objectives", json={"objective": "milk", "approved": True}).status_code == 422
    assert client.put("/preferences/Invalid", json={"value": "x"}).status_code == 422
    assert client.get("/plans/missing").status_code == 404
    assert client.post("/actions/missing/execute").status_code == 404
    assert client.post("/actions/missing/approve", json={}).status_code == 422


def test_planner_orders_ready_tasks_and_rejects_bad_graphs():
    first = Task(id="a", title="A", priority=1)
    second = Task(id="b", title="B", priority=5, depends_on=["a"])
    third = Task(id="c", title="C", priority=3)
    assert [t.id for t in Draft(tasks=[second, first, third]).tasks] == ["c", "a", "b"]
    for tasks in ([first, first], [second], [first.model_copy(update={"depends_on": ["b"]}), second]):
        with pytest.raises(ValidationError):
            Draft(tasks=tasks)


def test_invalid_provider_output_is_logged(tmp_path: Path):
    class InvalidProvider:
        def plan(self, objective: str, preferences: dict[str, str]) -> Draft:
            return Draft(tasks=[Task(id="one", title="One", priority=1)], groceries=["unknown"])

    with TestClient(create_app(tmp_path / "test.db", provider=InvalidProvider())) as api:
        assert api.post("/objectives", json={"objective": "Prepare"}).status_code == 422
        assert api.get("/plans").json() == []
        assert api.get("/activity").json()[0]["kind"] == "error"
