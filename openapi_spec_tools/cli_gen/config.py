"""Configuration data used to construct a CLI generator."""
from openapi_spec_tools.base_gen.config import BaseConfig


class CliConfig(BaseConfig):
    """Data elements accepted by the CliGenerator initializer.

    CLI-only options default to None so callers can tell a configured value
    from the generator default.
    """

    raw_body: bool | None = None
    no_arg_help: bool | None = None
    hide_deprecated: bool | None = None
