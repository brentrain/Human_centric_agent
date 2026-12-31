from collections import Counter
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

CATALOG = {"apple": 85, "banana": 60, "bread": 320, "milk": 250, "oats": 410}


class Line(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    item: str
    quantity: int = Field(gt=0)
    unit_cents: int = Field(gt=0)


class Basket(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    service: Literal["fictional_market"] = "fictional_market"
    operation: Literal["simulate_checkout"] = "simulate_checkout"
    currency: Literal["USD"] = "USD"
    lines: tuple[Line, ...] = Field(min_length=1)
    total_cents: int = Field(gt=0)


def price(items: list[str]) -> Basket:
    if any(item not in CATALOG for item in items):
        raise ValueError("Unknown grocery item")
    lines = tuple(Line(item=item, quantity=count, unit_cents=CATALOG[item])
                  for item, count in Counter(items).items())
    return Basket(lines=lines, total_cents=sum(x.quantity * x.unit_cents for x in lines))


class Connector(Protocol):
    def execute(self, action_id: str, basket: Basket) -> str: ...


class GrocerySimulator:
    def execute(self, action_id: str, basket: Basket) -> str:
        # No network, account, payment or order. The receipt is local and deterministic.
        return f"simulated-{action_id}"
