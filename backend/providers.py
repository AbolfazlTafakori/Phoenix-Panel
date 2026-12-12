from typing import Protocol
from decimal import Decimal
from dataclasses import dataclass


class Provider(Protocol):
    def provision(self, order_id: str, plan: dict) -> dict: ...
    def renew(self, order_id: str, service_id: str, plan: dict) -> dict: ...
    def usage(self, service_id: str) -> int: ...
    def suspend(self, service_id: str) -> None: ...
    def resume(self, service_id: str) -> None: ...
    def resetUsage(self, service_id: str) -> None: ...
    def reconcile(self, order_id: str) -> dict: ...


@dataclass(frozen=True)
class Transfer:
    txid: str
    network: str
    asset: str
    destination: str
    units: Decimal
    confirmations: int
    success: bool


class Observer(Protocol):
    def lookup(self, network: str, txid: str) -> Transfer | None: ...


def matches(actual: Transfer | None, expected: Transfer):
    return bool(
        actual
        and actual.success
        and actual.confirmations >= expected.confirmations
        and all(
            getattr(actual, f) == getattr(expected, f)
            for f in ("txid", "network", "asset", "destination", "units")
        )
    )
