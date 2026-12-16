"""Collection of types used throughout the project."""
from enum import Enum


class OasField(str, Enum):
    """Collection of OpenAPI specification fields."""

    ADDITIONAL_PROPS = "additionalProperties"
    ALL_OF = "allOf"
    ANY_OF = "anyOf"
    COMPONENTS = "components"
    CONTENT = "content"
    DEFAULT = "default"
    DEPRECATED = "deprecated"
    DESCRIPTION = "description"
    ENUM = "enum"
    FORMAT = "format"
    HEADERS = "headers"
    IN = "in"
    INFO = "info"
    ITEMS = "items"
    MAX = "maximum"
    MIN = "minimum"
    MIN_ITEMS = "minItems"
    NAME = "name"
    NULLABLE = "nullable"
    ONE_OF = "oneOf"
    OPENAPI = "openapi"
    OP_ID = "operationId"
    PARAMS = "parameters"
    PATHS = "paths"
    PROPS = "properties"
    READ_ONLY = "readOnly"
    REFS = "$ref"
    REQ_BODY = "requestBody"
    REQUIRED = "required"
    RESPONSES = "responses"
    SCHEMA = "schema"
    SCHEMAS = "schemas"
    SERVERS = "servers"
    SUMMARY = "summary"
    TAGS = "tags"
    TITLE = "title"
    TYPE = "type"
    URL = "url"

    X_DEPRECATED = "x-deprecated"
    X_COLLECT = "x-collection"
    X_FIELD = "x-field"
    X_METHOD = "x-method"
    X_PARENTS = "x-parents"
    X_PARENT_VARS = "x-parent-vars"
    X_PATH = "x-path"
    X_PATH_PARAMS = "x-path-params"
    X_REF = "x-reference"
    X_SINGLE = "x-forced-single"
    X_ENUM = "x-enum"


class HttpMethod(str, Enum):
    """HTTP methods defined on an OpenAPI Path Item Object."""

    DELETE = "delete"
    GET = "get"
    HEAD = "head"
    OPTIONS = "options"
    PATCH = "patch"
    POST = "post"
    PUT = "put"
    QUERY = "query"
    TRACE = "trace"

    @classmethod
    def is_value(cls, proposed: str) -> bool:
        """Check if the proposed value is one of the enum values."""
        try:
            cls(proposed.lower())
            return True
        except ValueError:
            return False


class ContentType(str, Enum):
    """Common HTTP content types."""

    APP_JSON = "application/json"
    APP_OCTETS = "application/octet-stream"
    APP_PDF = "application/pdf"
    APP_XML = "application/xml"
    APP_YAML = "application/yaml"
    APP_ZIP = "application/zip"
    APP_VJSON = "application/vnd.api+json"

    @classmethod
    def is_value(cls, proposed: str) -> bool:
        """Check if the proposed value is one of the enum values."""
        try:
            cls(proposed)
            return True
        except ValueError:
            return False
