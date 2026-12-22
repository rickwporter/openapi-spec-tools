"""Configuration data used to construct an API generator."""
from openapi_spec_tools.base_gen.config import BaseConfig


class ApiConfig(BaseConfig):
    """Data elements accepted by the ApiGenerator initializer.

    API generation currently uses the shared generator options. This type keeps
    API configuration distinct from CLI configuration.
    """
