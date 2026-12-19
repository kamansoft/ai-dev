"""Strategy registry with decorator-based registration."""

from typing import Any


class DuplicateStrategyError(RuntimeError):
    """Raised when two strategies register the same identifier."""


class Registry:
    """Ordered registry of installation strategies."""

    def __init__(self) -> None:
        self._strategies: dict[str, Any] = {}

    def register(self, strategy: Any) -> Any:
        """Register a strategy class and return it unchanged."""

        strategy_id = getattr(strategy, "id", None)
        if not isinstance(strategy_id, str) or not strategy_id:
            raise TypeError("a strategy must define a non-empty string id")
        if strategy_id in self._strategies:
            raise DuplicateStrategyError(
                f"duplicate strategy id {strategy_id!r}: "
                f"{self._strategies[strategy_id]!r} is already registered"
            )
        self._strategies[strategy_id] = strategy
        return strategy

    def all(self) -> tuple[Any, ...]:
        """Return registered strategies in stable identifier order."""

        return tuple(self._strategies[strategy_id] for strategy_id in sorted(self._strategies))

    def get(self, strategy_id: str) -> Any | None:
        """Return a strategy by identifier, or None when it is absent."""

        return self._strategies.get(strategy_id)


registry = Registry()


def register_strategy(strategy: Any) -> Any:
    """Register a strategy in the production registry."""

    return registry.register(strategy)


def all() -> tuple[Any, ...]:
    """Return all production strategies."""

    return registry.all()


def get(strategy_id: str) -> Any | None:
    """Return a production strategy by identifier."""

    return registry.get(strategy_id)
