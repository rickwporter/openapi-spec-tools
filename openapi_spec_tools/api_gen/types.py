"""Types used by API generation."""
from enum import Enum


class BodyType(str, Enum):
    """Different body types for API generated code."""

    FLAT = "flat"
    PROPERTY = "property"
    OPAQUE = "opaque"
