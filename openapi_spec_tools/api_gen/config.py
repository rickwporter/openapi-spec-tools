"""Configuration data used to construct an API generator."""
from openapi_spec_tools.api_gen.types import BodyType
from openapi_spec_tools.base_gen.config import BaseConfig


class ApiConfig(BaseConfig):
    """Data elements accepted by the ApiGenerator initializer.

    API-only options default to None so callers can tell a configured value
    from the generator default.
    """

    body_type: BodyType | None = None
