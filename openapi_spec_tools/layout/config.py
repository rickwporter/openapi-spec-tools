"""Configuration data used to construct a layout generator."""
from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel
from pydantic import ConfigDict

from openapi_spec_tools.core import ContentType


class LayoutConfig(BaseModel):
    """Data elements accepted by the LayoutGenerator initializer.

    The data elements intentionally default to None -- this is done
    to allow for determining which items are set vs just using default values.
    Unknown properties are rejected. ``from_yaml`` can ignore them when ``strict`` is false.
    """

    model_config = ConfigDict(extra="forbid")

    prefixes: str | list[str] | None = None
    max_help_length: int | None = None
    supported_content: list[ContentType] | None = None
    common_operations: dict[str, str] | None = None
    page_size_params: str | list[str] | None = None
    page_start_params: str | list[str] | None = None
    item_start_params: str | list[str] | None = None
    items_properties: str | list[str] | None = None
    # Top-level names or dotted paths such as "links.next". The first match is used.
    next_properties: str | list[str] | None = None
    next_headers: str | list[str] | None = None
    # Property names written as summaryFields. Matched on pagination `items` schema when set,
    # otherwise the top-level response object.
    summary_fields: str | list[str] | None = None

    @classmethod
    def from_yaml(cls, filename: str | Path, strict: bool = True) -> LayoutConfig:
        """Read configuration properties from a YAML file.

        Unknown properties are an error when ``strict`` is true. Set ``strict``
        to false to ignore them.
        """
        path = Path(filename)
        if not path.exists():
            raise FileNotFoundError(filename)

        with open(path, encoding="utf-8", newline="\n") as fp:
            data = yaml.safe_load(fp) or {}

        if not strict and isinstance(data, dict):
            known = set(cls.model_fields)
            data = {key: value for key, value in data.items() if key in known}

        return cls.model_validate(data)
