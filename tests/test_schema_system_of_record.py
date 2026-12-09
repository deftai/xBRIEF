from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import pytest

SOR_SHARED_DEFS = (
    "Architecture",
    "SystemOfRecord",
    "StateSurface",
    "StateClassification",
    "StorageDeclaration",
    "ReferenceApplication",
)

# `architecture` lands in the current version only; earlier published schemas stay as released.
SOR_SCHEMA_FILES = ("xbrief-core-0.8.schema.json", "xbrief-core.schema.json")
PRE_SOR_SCHEMA_FILES = ("xbrief-core-0.6.schema.json", "xbrief-core-0.7.schema.json")

EXAMPLE_FILE = Path("examples") / "system-of-record-plan.xbrief.json"


def _load_schema(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _schema(repo_root: Path, name: str) -> dict[str, Any]:
    return _load_schema(repo_root / "schemas" / name)


def _example(repo_root: Path) -> dict[str, Any]:
    return json.loads((repo_root / EXAMPLE_FILE).read_text(encoding="utf-8"))


def _errors(schema: dict[str, Any], doc: dict[str, Any]) -> list[str]:
    validator_cls = jsonschema.validators.validator_for(schema)
    validator_cls.check_schema(schema)
    return [error.message for error in validator_cls(schema).iter_errors(doc)]


def _surface(doc: dict[str, Any]) -> dict[str, Any]:
    return doc["plan"]["architecture"]["systemOfRecord"]["stateSurfaces"][0]


def _system_of_record(doc: dict[str, Any]) -> dict[str, Any]:
    return doc["plan"]["architecture"]["systemOfRecord"]


# --- structure: what the schema files declare ---------------------------------------------------


def test_system_of_record_schema_requires_at_least_one_state_surface(
    repo_root: Path,
) -> None:
    schema = _schema(repo_root, "xbrief-core.schema.json")
    system_of_record = schema["$defs"]["SystemOfRecord"]

    state_surfaces = system_of_record["properties"]["stateSurfaces"]

    assert state_surfaces["minItems"] == 1


def test_storage_declaration_array_requires_at_least_one_entry(repo_root: Path) -> None:
    schema = _schema(repo_root, "xbrief-core.schema.json")
    storage_declaration = schema["$defs"]["StorageDeclaration"]

    array_branch = next(
        option for option in storage_declaration["oneOf"] if option["type"] == "array"
    )
    assert array_branch["minItems"] == 1


def test_system_of_record_defs_match_between_current_and_0_8_schema(
    repo_root: Path,
) -> None:
    current = _schema(repo_root, "xbrief-core.schema.json")
    versioned = _schema(repo_root, "xbrief-core-0.8.schema.json")

    for def_name in SOR_SHARED_DEFS:
        assert versioned["$defs"][def_name] == current["$defs"][def_name]

    current_plan_props = current["$defs"]["Plan"]["properties"]
    assert (
        versioned["$defs"]["Plan"]["properties"]["architecture"]
        == current_plan_props["architecture"]
    )
    for schema in (current, versioned):
        assert "architecture" not in schema["$defs"]["xBRIEFInfo"]["properties"]


@pytest.mark.parametrize("schema_file", PRE_SOR_SCHEMA_FILES)
def test_published_schemas_before_0_8_are_unchanged(
    repo_root: Path, schema_file: str
) -> None:
    schema = _schema(repo_root, schema_file)

    assert "architecture" not in schema["$defs"]["Plan"]["properties"]
    for def_name in SOR_SHARED_DEFS:
        assert def_name not in schema["$defs"]


# --- behaviour: the schemas must actually accept and reject documents ---------------------------


@pytest.mark.parametrize("schema_file", SOR_SCHEMA_FILES)
def test_example_validates(repo_root: Path, schema_file: str) -> None:
    assert _errors(_schema(repo_root, schema_file), _example(repo_root)) == []


INVALID_MUTATIONS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "empty stateSurfaces": lambda d: _system_of_record(d).update(stateSurfaces=[]),
    "missing stateSurfaces": lambda d: _system_of_record(d).pop("stateSurfaces"),
    "unknown classification": lambda d: _surface(d).update(
        classification="not_a_class"
    ),
    "missing classification": lambda d: _surface(d).pop("classification"),
    "missing name": lambda d: _surface(d).pop("name"),
    "empty name": lambda d: _surface(d).update(name=""),
    "empty approvedStorage array": lambda d: _surface(d).update(approvedStorage=[]),
    "empty forbiddenStorage array": lambda d: _surface(d).update(forbiddenStorage=[]),
    "reference application without name": lambda d: _system_of_record(d)[
        "referenceApplications"
    ][0].pop("name"),
    "architecture not an object": lambda d: d["plan"].update(architecture=[]),
}


@pytest.mark.parametrize("schema_file", SOR_SCHEMA_FILES)
@pytest.mark.parametrize(
    "mutate", INVALID_MUTATIONS.values(), ids=INVALID_MUTATIONS.keys()
)
def test_invalid_system_of_record_is_rejected(
    repo_root: Path, schema_file: str, mutate: Callable[[dict[str, Any]], Any]
) -> None:
    doc = _example(repo_root)
    mutate(doc)

    assert _errors(_schema(repo_root, schema_file), doc), "expected a validation error"


@pytest.mark.parametrize("schema_file", SOR_SCHEMA_FILES)
def test_unknown_keys_inside_the_architecture_block_are_accepted(
    repo_root: Path, schema_file: str
) -> None:
    doc = copy.deepcopy(_example(repo_root))
    _surface(doc)["customKey"] = "kept"
    _system_of_record(doc)["customRecord"] = {"x": 1}
    doc["plan"]["architecture"]["futureRecord"] = {"x": 1}

    assert _errors(_schema(repo_root, schema_file), doc) == []
