from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from dix.core.composition import CompositionOwnerComponent, CompositionRuntimeContext


class ReferenceApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class BuilderLoomConfigurationError(ValueError):
    """Raised when a local Builder Loom configuration is not closed."""


class BuilderLoomObjectError(LookupError):
    """Raised when an object selection is not create or product."""


class Runtime:
    """A fixed process-local view of one immediate-owner Builder, not a graph parser."""

    def __init__(
        self,
        *,
        context: CompositionRuntimeContext,
        config: Mapping[str, object],
        owner: CompositionOwnerComponent,
        reference: ReferenceApi,
    ) -> None:
        if set(config) != {"builder", "create_description", "product_description"}:
            raise BuilderLoomConfigurationError(
                "Builder Loom config requires exactly builder, create_description, product_description"
            )
        builder = config["builder"]
        if not isinstance(builder, str) or not builder.isidentifier():
            raise BuilderLoomConfigurationError("builder must be a non-empty flat identifier")
        for key in ("create_description", "product_description"):
            if not isinstance(config[key], str) or not config[key].strip():
                raise BuilderLoomConfigurationError(f"{key} must be a non-empty string")
        self._create_description = config["create_description"]
        self._product_description = config["product_description"]
        self._validate = owner.bind_dependency(builder, "validate")
        self._create = owner.bind_dependency(builder, "create")
        self._reference = reference.require("execute")

    def execute(self, value: object, object_id: str | None = None) -> list[dict[str, object]]:
        if object_id is None:
            return [self._reference({"object_id": "create",
                                     "description": self._create_description,
                                     "value": self._validate(value)})]
        if not isinstance(object_id, str) or object_id not in {"create", "product"}:
            raise BuilderLoomObjectError("object_id must be create or product")
        if object_id == "product":
            return []
        return [self._reference({"object_id": "product",
                                 "description": self._product_description,
                                 "value": self._create(value)})]
