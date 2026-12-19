"""Configuration data used to construct a base generator."""
from __future__ import annotations

from enum import Enum
from pathlib import Path

import yaml
from pydantic import BaseModel

from openapi_spec_tools.core import ContentType


class ErrorHandling(str, Enum):
    """How generation treats errors such as duplicate arguments."""

    IGNORE = "ignore"
    DEFER = "defer"
    IMMEDIATE = "immediate"


class GeneratorConfig(BaseModel):
    """Data elements accepted by the BaseGenerator initializer.

    Most of the data elements intentionally default to None -- this is done
    to allow for determining which items are set vs just using default values.
    """

    package_name: str | None = None
    supported_content: list[ContentType] | None = None
    max_help_length: int | None = None
    reserved: set[str] | None = None
    conflict_suffix: str | None = None
    copyright: str | None = None
    infra_files: dict[str, str] | None = None
    infra_replacements: dict[str, str] | None = None
    test_files: dict[str, str] | None = None
    test_replacements: dict[str, str] | None = None
    env_host: str | list[str] | None = None
    env_key: str | list[str] | None = None
    env_timeout: str | list[str] | None = None
    env_log_level: str | list[str] | None = None
    default_host: str | None = None
    default_log_level: str | None = None
    default_timeout: int | None = None
    error_handling: ErrorHandling | None = None
    raw_body: bool | None = None
    no_arg_help: bool | None = None
    hide_deprecated: bool | None = None

    @classmethod
    def from_yaml(cls, filename: str | Path, strict: bool = True) -> GeneratorConfig:
        """Read configuration properties from a YAML file.

        Unknown properties are an error when ``strict`` is true.
        """
        path = Path(filename)
        if not path.exists():
            raise FileNotFoundError(filename)

        with open(path, encoding="utf-8", newline="\n") as fp:
            data = yaml.safe_load(fp) or {}

        extra = "forbid" if strict else "ignore"
        return cls.model_validate(data, extra=extra)

    @staticmethod
    def resolve_path_keys(original: dict[str, str] | None) -> dict[Path, str]:
        """Resolve the key string to a Path."""
        if not original:
            return original

        result: dict[Path, str] = {}
        base_dir = Path(__file__).parent.parent
        base_name = base_dir.name + "/"
        for key, value in original.items():
            updated_key = base_dir / key.split(base_name)[1] if base_name in key else Path(key)
            # TODO: warn if updated key does not exist?
            result[updated_key] = value

        return result
