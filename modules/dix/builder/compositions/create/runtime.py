from __future__ import annotations

from collections.abc import Mapping

from dix.core.composition import CompositionOwnerComponent, CompositionRuntimeContext


class BuilderConfigurationError(ValueError):
    """Raised when a directed Builder configuration is not closed or owner-local."""


class Runtime:
    """Bind one immediate-owner contract and handler, without owning their effects."""

    def __init__(
        self,
        *,
        context: CompositionRuntimeContext,
        config: Mapping[str, object],
        owner: CompositionOwnerComponent,
    ) -> None:
        if set(config) != {"contract", "handler"}:
            raise BuilderConfigurationError("Builder config requires exactly contract and handler")
        contract, handler = config["contract"], config["handler"]
        if not isinstance(contract, str) or not contract.isidentifier():
            raise BuilderConfigurationError("contract must be a non-empty flat identifier")
        if not isinstance(handler, str) or not handler.isidentifier():
            raise BuilderConfigurationError("handler must be a non-empty flat identifier")
        if handler in {"validate", "create"}:
            raise BuilderConfigurationError("handler must not reference validate or create")
        self._process_input = owner.bind_dependency(contract, "process_input")
        self._handler = owner.bind_function(handler)
        self._process_output = owner.bind_dependency(contract, "process_output")

    def validate(self, value: object) -> object:
        return self._process_input(value)

    def create(self, value: object) -> object:
        definition = self._process_input(value)
        product = self._handler(definition)
        return self._process_output(product)
