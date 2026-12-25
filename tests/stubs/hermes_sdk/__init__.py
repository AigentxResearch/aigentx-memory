"""Minimal `hermes_sdk` stand-in for environments without a Hermes install.

Used only by tests/CI (see tests/stubs/README note in CONTRIBUTING.md).
Production installs must use the real SDK shipped with Hermes.
This stub mirrors just the surface `__init__.py` consumes:
`Plugin` with a `memory(factory)` registration, and `memory_factory`
as a property returning the registered factory callable.
"""

from __future__ import annotations

from typing import Callable, Optional


class Plugin:
    def __init__(self) -> None:
        self._memory: Optional[Callable] = None

    def memory(self, factory: Callable) -> None:
        """Register the memory provider factory (one per plugin)."""
        if self._memory is not None:
            raise ValueError("Only one memory factory is allowed")
        self._memory = factory

    @property
    def memory_factory(self) -> Optional[Callable]:
        """The declared memory provider factory, if any."""
        return self._memory
