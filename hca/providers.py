import re
from collections.abc import Mapping
from typing import Protocol

from .planner import Draft, Task


class Provider(Protocol):
    def plan(self, objective: str, preferences: Mapping[str, str]) -> Draft: ...


class MockProvider:
    """Deterministic English demo. Unknown requests receive a manual plan."""

    def plan(self, objective: str, preferences: Mapping[str, str]) -> Draft:
        text = objective.lower()
        items = re.findall(r"\b(apples?|bread|milk|oats|bananas?)\b", text)
        if items or re.search(r"\b(groceries|grocery|shopping)\b", text):
            if not items:
                items = re.findall(r"\b(apples?|bread|milk|oats|bananas?)\b",
                                   preferences.get("grocery_items", "").lower())
            items = [item.rstrip("s") if item in ("apples", "bananas") else item
                     for item in items]
            return Draft(
                tasks=[
                    Task(id="list", title="Identify grocery items", priority=5),
                    Task(id="basket", title="Price the simulated basket", priority=3,
                         depends_on=["list"]),
                ],
                groceries=items or ["apple", "oats"],
            )
        return Draft(tasks=[
            Task(id="review", title=f"Review the goal: {objective[:200]}", priority=5),
            Task(id="prepare", title="Identify missing information and options",
                 priority=3, depends_on=["review"]),
            Task(id="decide", title="Choose the next step", priority=1,
                 depends_on=["prepare"]),
        ])
