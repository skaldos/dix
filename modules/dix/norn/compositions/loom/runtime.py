from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Protocol

from dix.core.composition import CompositionOwnerComponent, CompositionRuntimeContext


class LoomSpecificationError(ValueError):
    """Raised when a Loom specification is invalid."""


class LoomPathError(LoomSpecificationError):
    """Raised when an owner-local Loom specification path is invalid."""


class LoomObjectError(LookupError):
    """Raised when a selected object ID is not declared by this Loom."""


class LoomProjectionError(ValueError):
    """Raised when a declared projection cannot be applied to a value."""


class LoomExecutionError(RuntimeError):
    """Raised when a bound Knot violates the Loom execution boundary."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


@dataclass(frozen=True)
class ProjectionSpecification:
    target: str
    fields: tuple[str, ...] | None


@dataclass(frozen=True)
class ObjectSpecification:
    id: str
    description: str
    strand: str
    knot: str | None
    field: str | None
    offers: tuple[ProjectionSpecification, ...]


@dataclass(frozen=True)
class LoomSpecification:
    id: str
    entry: tuple[ProjectionSpecification, ...]
    objects: Mapping[str, ObjectSpecification]
    path: Path

    def __post_init__(self) -> None:
        object.__setattr__(self, "objects", MappingProxyType(dict(self.objects)))


class Runtime:
    """Execute one immutable Loom through immediate-owner Strands and Knots."""

    def __init__(
        self,
        *,
        context: CompositionRuntimeContext,
        config: Mapping[str, object],
        object_reference: Api,
        owner: CompositionOwnerComponent,
    ) -> None:
        self.context = context
        self.config = config
        self.specification = _load_loom_specification(
            context.config_base_dir,
            config.get("spec"),
        )
        self._reference = object_reference.require("execute")
        self._strands: dict[str, Callable[[object], object]] = {}
        self._knots: dict[str, Callable[[object], object]] = {}
        for specification in self.specification.objects.values():
            if specification.strand not in self._strands:
                self._strands[specification.strand] = owner.bind_dependency(
                    specification.strand,
                    "execute",
                )
            if specification.knot is not None and specification.knot not in self._knots:
                self._knots[specification.knot] = owner.bind_dependency(
                    specification.knot,
                    "execute",
                )

    def execute(
        self,
        value: object,
        object_id: str | None = None,
    ) -> list[dict[str, object]]:
        """Offer entry references or follow exactly one owner-local object ID."""
        if object_id is None:
            return self._references(value, self.specification.entry)
        if not isinstance(object_id, str) or not object_id.strip():
            raise LoomObjectError("object_id must be a non-empty string")
        try:
            specification = self.specification.objects[object_id]
        except KeyError as exc:
            raise LoomObjectError(f"unknown Loom object_id: {object_id}") from exc

        result = self._strands[specification.strand](value)
        if specification.knot is not None:
            assert specification.field is not None
            knot_result = self._knots[specification.knot]({specification.field: result})
            if not isinstance(knot_result, Mapping):
                raise LoomExecutionError("Loom Knot must return a mapping")
            if specification.field not in knot_result:
                raise LoomExecutionError(
                    f"Loom Knot result is missing selected field: {specification.field}"
                )
            result = knot_result[specification.field]
        return self._references(result, specification.offers)

    def _references(
        self,
        value: object,
        projections: tuple[ProjectionSpecification, ...],
    ) -> list[dict[str, object]]:
        references: list[dict[str, object]] = []
        for projection in projections:
            target = self.specification.objects[projection.target]
            projected = _project(value, projection)
            materialized = self._strands[target.strand](projected)
            reference = self._reference(
                {
                    "object_id": target.id,
                    "description": target.description,
                    "value": materialized,
                }
            )
            if not isinstance(reference, dict):
                raise LoomExecutionError("object reference strand must return a dictionary")
            references.append(reference)
        return references


def _project(value: object, projection: ProjectionSpecification) -> object:
    if projection.fields is None:
        return value
    if not isinstance(value, Mapping):
        raise LoomProjectionError(
            f"projection to '{projection.target}' requires a mapping for fields"
        )
    missing = tuple(field for field in projection.fields if field not in value)
    if missing:
        raise LoomProjectionError(
            f"projection to '{projection.target}' is missing fields: {', '.join(missing)}"
        )
    return {field: value[field] for field in projection.fields}


def _load_loom_specification(base_dir: Path, configured_path: object) -> LoomSpecification:
    root = base_dir.expanduser().resolve()
    path = _resolve_owner_file(root, configured_path)
    document = _load_toml(path)
    _require_keys(document, {"loom", "entry", "objects"}, label="Loom spec")

    loom = _require_table(document["loom"], label="loom")
    _require_keys(loom, {"id"}, label="loom")
    loom_id = _require_non_empty_string(loom["id"], label="loom.id")

    raw_objects = _require_table(document["objects"], label="objects")
    if not raw_objects:
        raise LoomSpecificationError("objects must not be empty")
    objects: dict[str, ObjectSpecification] = {}
    for raw_object_id, raw_object in raw_objects.items():
        object_id = _require_non_empty_string(raw_object_id, label="object ID")
        if object_id in objects:
            raise LoomSpecificationError(f"duplicate normalized object ID: {object_id}")
        table = _require_table(raw_object, label=f"object '{object_id}'")
        _require_keys(
            table,
            {"description", "strand", "offers"},
            optional={"knot", "field"},
            label=f"object '{object_id}'",
        )
        description = _require_non_empty_string(
            table["description"],
            label=f"object '{object_id}'.description",
        )
        strand = _require_identifier(table["strand"], label=f"object '{object_id}'.strand")
        knot = table.get("knot")
        field = table.get("field")
        if (knot is None) != (field is None):
            raise LoomSpecificationError(
                f"object '{object_id}' must declare knot and field together"
            )
        normalized_knot = (
            _require_identifier(knot, label=f"object '{object_id}'.knot")
            if knot is not None
            else None
        )
        normalized_field = (
            _require_identifier(field, label=f"object '{object_id}'.field")
            if field is not None
            else None
        )
        objects[object_id] = ObjectSpecification(
            id=object_id,
            description=description,
            strand=strand,
            knot=normalized_knot,
            field=normalized_field,
            offers=_normalize_projections(
                table["offers"],
                label=f"object '{object_id}'.offers",
            ),
        )

    entry = _normalize_projections(document["entry"], label="entry")
    for source, projections in (
        (("entry",), entry),
        *((("object", object_id), item.offers) for object_id, item in objects.items()),
    ):
        for projection in projections:
            if projection.target not in objects:
                label = source[0] if len(source) == 1 else f"object '{source[1]}'"
                raise LoomSpecificationError(
                    f"{label} references unknown target: {projection.target}"
                )
    return LoomSpecification(id=loom_id, entry=entry, objects=objects, path=path)


def _normalize_projections(raw: object, *, label: str) -> tuple[ProjectionSpecification, ...]:
    if not isinstance(raw, list):
        raise LoomSpecificationError(f"{label} must be an array of tables")
    projections: list[ProjectionSpecification] = []
    for index, raw_projection in enumerate(raw):
        item_label = f"{label}[{index}]"
        projection = _require_table(raw_projection, label=item_label)
        _require_keys(
            projection,
            {"target"},
            optional={"value", "fields"},
            label=item_label,
        )
        target = _require_non_empty_string(projection["target"], label=f"{item_label}.target")
        has_value = "value" in projection
        has_fields = "fields" in projection
        if has_value == has_fields:
            raise LoomSpecificationError(
                f"{item_label} must declare exactly one of value or fields"
            )
        fields: tuple[str, ...] | None = None
        if has_value:
            if projection["value"] is not True:
                raise LoomSpecificationError(f"{item_label}.value must be true")
        else:
            raw_fields = projection["fields"]
            if not isinstance(raw_fields, list) or not raw_fields:
                raise LoomSpecificationError(f"{item_label}.fields must be a non-empty array")
            normalized_fields = tuple(
                _require_non_empty_string(field, label=f"{item_label}.fields")
                for field in raw_fields
            )
            if len(set(normalized_fields)) != len(normalized_fields):
                raise LoomSpecificationError(f"{item_label}.fields must not contain duplicates")
            fields = normalized_fields
        projections.append(ProjectionSpecification(target=target, fields=fields))
    return tuple(projections)


def _resolve_owner_file(root: Path, configured_path: object) -> Path:
    configured = _require_non_empty_string(configured_path, label="Loom spec path")
    relative = Path(configured)
    if relative.is_absolute():
        raise LoomPathError("Loom spec path must be relative to config base directory")
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root):
        raise LoomPathError(f"Loom spec path escapes config base directory: {configured}")
    if not candidate.is_file():
        raise LoomPathError(f"Loom spec path is not a regular file: {configured}")
    return candidate


def _load_toml(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise LoomSpecificationError(f"cannot parse Loom spec: {exc}") from exc


def _require_table(value: object, *, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise LoomSpecificationError(f"{label} must be a table")
    if any(not isinstance(key, str) for key in value):
        raise LoomSpecificationError(f"{label} keys must be strings")
    return value


def _require_keys(
    value: Mapping[str, Any],
    required: set[str],
    *,
    optional: set[str] | None = None,
    label: str,
) -> None:
    allowed = required | (optional or set())
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise LoomSpecificationError(f"{label} has unknown keys: {', '.join(unknown)}")
    missing = sorted(required - set(value))
    if missing:
        raise LoomSpecificationError(f"{label} is missing required keys: {', '.join(missing)}")


def _require_identifier(value: object, *, label: str) -> str:
    normalized = _require_non_empty_string(value, label=label)
    if not normalized.isidentifier():
        raise LoomSpecificationError(f"{label} must be a flat identifier: {normalized!r}")
    return normalized


def _require_non_empty_string(value: object, *, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LoomSpecificationError(f"{label} must be a non-empty string")
    return value.strip()
