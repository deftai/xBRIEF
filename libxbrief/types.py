"""Shared type aliases for libxbrief."""

from __future__ import annotations

from typing import Any, TypeAlias

JSONPrimitive: TypeAlias = None | bool | int | float | str
JSONValue: TypeAlias = JSONPrimitive | dict[str, "JSONValue"] | list["JSONValue"]
JSONObject: TypeAlias = dict[str, JSONValue]

AnyMapping: TypeAlias = dict[str, Any]
