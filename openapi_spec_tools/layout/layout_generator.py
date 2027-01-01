"""Declares the LayoutGenerator for inferring a layout from an OpenAPI specification."""
from copy import deepcopy
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from typing import Any

from openapi_spec_tools.base_gen.utils import simple_escape
from openapi_spec_tools.base_gen.utils import to_kebab_case
from openapi_spec_tools.base_gen.utils import to_snake_case
from openapi_spec_tools.base_gen.utils import to_tokens
from openapi_spec_tools.core import DEFAULT_SUPPORTED_CONTENT
from openapi_spec_tools.core import ContentType
from openapi_spec_tools.core import HttpMethod
from openapi_spec_tools.core import OasField
from openapi_spec_tools.core import _or
from openapi_spec_tools.core import expand_schema
from openapi_spec_tools.core import get_logger
from openapi_spec_tools.core import map_operations
from openapi_spec_tools.core import operation_id
from openapi_spec_tools.core import operation_is_deprecated
from openapi_spec_tools.layout.config import LayoutConfig
from openapi_spec_tools.layout.types import LayoutNode
from openapi_spec_tools.layout.types import PaginationNames
from openapi_spec_tools.layout.utils import DEFAULT_START
from openapi_spec_tools.layout.utils import path_to_parts

CREATE = "create"
DELETE = "delete"
LIST = "list"
SET = "set"
SHOW = "show"
UPDATE = "update"

DEDUP_SUFFIX_COMMANDS = (CREATE, UPDATE, DELETE, SET, LIST, SHOW)
COMMAND_SUFFIXES = ("bulk", "many", "one", "all")

DEFAULT_HELP = "CLI to manage your application"
DEFAULT_MAX_HELP_LENGTH = 80
DEFAULT_OPERATION_MAP = {
    "add": CREATE,
    "create": CREATE,
    "post": CREATE,
    "delete": DELETE,
    "remove": DELETE,
    "list": LIST,
    "retrieve": SHOW,
    "get": SHOW,
    "update": UPDATE,
    "patch": UPDATE,
    "put": SET,
}

logger = get_logger(__name__)

def _to_list(data: str | list[str] | None) -> list[str]:
    """Convert the data (either a str or list[str]) to a list[str]."""
    if not data:
        return []
    return [data] if isinstance(data, str) else data


def _get_property_schema(properties: dict[str, Any], path: str) -> dict[str, Any]:
    """Return the schema named by ``path``.

    A path without a dot is a top-level property. A dotted path such as ``links.next``
    walks nested object properties. Returns an empty dict when the path does not name a schema.
    """
    if not path or not isinstance(properties, dict):
        return {}

    props = properties
    item: dict[str, Any] = {}
    for key in path.split("."):
        if not isinstance(props, dict):
            return {}
        item = props.get(key)
        if not isinstance(item, dict):
            return {}
        props = item.get(OasField.PROPS)

    return item


def _get_property_type(properties: dict[str, Any], path: str) -> str | None:
    """Return the type of the response property named by ``path``.

    A path without a dot is a top-level property. A dotted path such as ``links.next``
    walks nested object properties. Returns None when the property is missing or has no type.
    """
    return _get_property_schema(properties, path).get(OasField.TYPE)


class LayoutGenerator:
    """Generates a layout from the OpenAPI spec."""

    def __init__(
        self,
        oas: dict[str, Any],
        config: LayoutConfig | None = None,
        prefixes: str | list[str] | None = None,
        max_help_length: int | None = None,
        supported_content: list[ContentType] | None = None,
        common_operations: dict[str, str] | None = None,
        page_size_params: str | list[str] | None = None,
        page_start_params: str | list[str] | None = None,
        item_start_params: str | list[str] | None = None,
        items_properties: str | list[str] | None = None,
        next_properties: str | list[str] | None = None,
        next_headers: str | list[str] | None = None,
        summary_fields: str | list[str] | None = None,
        include_deprecated: bool | None = None,
    ):
        """Initialize the generator with internal values.

        Constructor arguments take precedence over ``config``, which takes precedence over the built-in defaults.
        The path prefix defaults to an empty string when neither the argument nor the config sets it.
        Pagination names and summary fields default to an empty list when neither the argument nor the config
        sets them. ``include_deprecated`` defaults to false, so deprecated operations are left out of the layout.
        """
        config = config or LayoutConfig()
        self.paths = oas.get(OasField.PATHS, {})
        self.components = oas.get(OasField.COMPONENTS, {})
        self.description = oas.get(OasField.INFO, {}).get(OasField.DESCRIPTION)
        self.prefixes = _to_list(_or(prefixes, config.prefixes, None))
        self.max_help_length = _or(max_help_length, config.max_help_length, DEFAULT_MAX_HELP_LENGTH)
        self.supported_response_content = _or(supported_content, config.supported_content, DEFAULT_SUPPORTED_CONTENT)
        self.common_ops = _or(common_operations, config.common_operations, DEFAULT_OPERATION_MAP)

        self.page_size_params = _to_list(_or(page_size_params, config.page_size_params))
        self.page_start_params = _to_list(_or(page_start_params, config.page_start_params))
        self.item_start_params = _to_list(_or(item_start_params, config.item_start_params))
        self.items_properties = _to_list(_or(items_properties, config.items_properties))
        self.next_properties = _to_list(_or(next_properties, config.next_properties))
        self.next_headers = _to_list(_or(next_headers, config.next_headers))
        self.summary_fields = _to_list(_or(summary_fields, config.summary_fields))
        self.include_deprecated = _or(include_deprecated, config.include_deprecated, False)
        self.info_count = 30
        self.info_duration = timedelta(seconds=2)

    @staticmethod
    def parts_to_commands(path_parts: list[str]) -> list[str]:
        """Convert list of path parts to list of commands."""
        return [to_kebab_case(part) for part in path_parts]

    @staticmethod
    def commands_to_identifier(commands: list[str]) -> str:
        """Convert the list of commands into an identifier."""
        return "_".join([to_snake_case(x).replace("-", "_") for x in commands])

    @staticmethod
    def find_parameter(params: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
        """Find the parameter matching the provided name (if possible)."""
        for p in params:
            if p.get(OasField.NAME) == name:
                return p
        return None

    @staticmethod
    def is_deprecated(op_data: dict[str, Any]) -> bool:
        """Return true when the operation is marked deprecated.

        OpenAPI ``deprecated: true`` and a set ``x-deprecated`` extension both count.
        This was one as a staticmethod to allow override, if this definition does not meet your need.
        """
        return operation_is_deprecated(op_data)


    def short_help(self, help: str) -> str:
        """Shortens a long help string into something more managable."""
        if len(help) > self.max_help_length:
            help = help.split(". ", maxsplit=1)[0].strip()[:self.max_help_length] + '...'
        return simple_escape(help)

    def get_model(self, full_name: str) -> dict[str, Any]:
        """Get the model from reference name."""
        keys = [
            item for item in full_name.split('/')
            if item and item not in ['#', OasField.COMPONENTS.value]
        ]
        if not keys:
            return None

        value = self.components
        for k in keys:
            value = value.get(k)
            if not value:
                return None

        return value

    def update_reference(self, prop: dict[str, Any]) -> dict[str, Any]:
        """Update a property's reference."""
        reference = prop.get(OasField.REFS, "")
        sub_model = self.get_model(reference) or {}
        prop.update(sub_model)

        return prop

    def get_response_headers(self, op_data: dict[str, Any]) -> dict[str, Any] | None:
        """Get the response headers (if any)."""
        responses = op_data.get(OasField.RESPONSES, {})
        for code, data in responses.items():
            # only look at successful responses
            if not code.startswith("2"):
                continue

            headers = data.get(OasField.HEADERS)
            if headers:
                return headers

        return None

    def get_response_body(self, op_data: dict[str, Any]) -> dict[str, Any] | None:
        """Get the response body schema with ``$ref`` and ``allOf`` expanded."""
        responses = op_data.get(OasField.RESPONSES, {})
        for code, data in responses.items():
            # only look at successful responses
            if not code.startswith("2"):
                continue

            content_data = data.get(OasField.CONTENT, {})
            for content_type, content_details in content_data.items():
                if content_type not in self.supported_response_content:
                    continue

                schema = content_details.get(OasField.SCHEMA)
                if not schema:
                    continue

                reference = schema.get(OasField.REFS)
                return expand_schema(schema, self.components, reference)

        return None

    def suggest_command(self, op_data: dict[str, Any], pagination: PaginationNames | None) -> str:
        """Suggest a command based on the method and operationId."""
        # the patch/put methods often have similar operationId's so handle those first
        op_id = op_data.get(OasField.OP_ID)  # was set level above this
        _method = op_data.get(OasField.X_METHOD).lower()
        if _method == "put":
            return SET
        if _method == "patch":
            return UPDATE
        if _method == "get" and pagination:
            return LIST

        operation = to_tokens(op_id)
        begin = operation[0]
        if begin in self.common_ops:
            return self.common_ops.get(begin)
        end = operation[-1]
        if end in self.common_ops:
            return self.common_ops.get(end)
        for segment in operation:
            if segment in self.common_ops:
                return self.common_ops.get(segment)

        # default to using the method... last resort because get single-item and list use same
        return self.common_ops.get(_method, _method)

    def get_or_create_node_with_parents(self, node: LayoutNode, commands: list[str]) -> LayoutNode:
        """Create the node for the current commands and any required parents."""
        if not commands:
            return node

        existing = node.find(*commands)
        if existing:
            return existing

        current = node
        for cmd_len in range(1, len(commands)):
            parent_cmds = commands[:cmd_len]
            command = parent_cmds[cmd_len - 1]
            child = current.find(command)
            if not child:
                description = "Manage " + " ".join(parent_cmds)
                child = LayoutNode(
                    command=command,
                    identifier=self.commands_to_identifier(parent_cmds),
                    description=description,
                )
                current.children.append(child)
            current = child

        identifier = self.commands_to_identifier(commands)
        description = "Manage " + " ".join(commands)
        path_node = LayoutNode(command=commands[-1], identifier=identifier, description=description)
        current.children.append(path_node)
        return path_node

    def _get_param_pagination(self, op_data: dict[str, Any]) -> dict[str, str]:
        """Get the PaginationNames constructor values which come from the parameters.

        The propertiy names include 'page_size', 'page_start', 'item_start'.
        """
        args = {}
        params = op_data.get(OasField.PARAMS, [])

        def _expand_param(param: dict[str, Any]) -> dict[str, Any]:
            # use as-is if name is present
            if param.get(OasField.NAME):
                return param

            # otherwise, attempt to update reference
            return self.update_reference(param)

        # update/expand parameters
        params = [_expand_param(deepcopy(param)) for param in params]

        def _param_args(arg_name: str, param_names: list[str]) -> None:
            for name in param_names:
                if self.find_parameter(params, name):
                    args[arg_name] = name
                    return
            return

        _param_args('page_size', self.page_size_params)
        _param_args('page_start', self.page_start_params)
        _param_args('item_start', self.item_start_params)

        if args.get('item_start') and args.get('page_start'):
            args.pop('page_start')

        return args

    def _get_response_pagination(self, op_data: dict[str, Any]) -> dict[str, str]:
        """Get the PaginationNames constructor values which come from the response body.

        The property names include 'items_property', 'next_property'.
        """
        args = {}
        body = self.get_response_body(op_data) or {}
        properties = body.get(OasField.PROPS, {})

        def _prop_args(arg_name: str, prop_names: list[str], allowed_types: list[str] | None = None) -> None:
            for name in prop_names:
                found = _get_property_type(properties, name)
                if not found:
                    continue
                if not allowed_types or found in allowed_types:
                    args[arg_name] = name
                    return
            return

        _prop_args('items_property', self.items_properties, ["array"])
        _prop_args('next_property', self.next_properties)

        return args

    def _get_header_pagination(self, op_data: dict[str, Any]) -> dict[str, str]:
        """Get the PaginationNames constructor values which come from the headers.

        The property names include 'next_header'.
        """
        args = {}
        headers = self.get_response_headers(op_data) or {}
        for name in self.next_headers:
            if name in headers:
                args['next_header'] = name
                break

        return args

    def get_pagination(self, op_data: dict[str, Any]) -> PaginationNames | None:
        """Determine pagination parameters from the operation data.

        ``next_properties`` may name a top-level field or a dotted path such as ``links.next``.
        The first listed name that exists on the response schema is used.
        When both a page-start and an item-start parameter match, only the item start is kept.
        """
        args = {}

        if any((self.page_size_params, self.page_start_params, self.item_start_params)):
            args.update(self._get_param_pagination(op_data))

        # if there are no query parameters for pagination, then there should not be any body/header pagination params
        if not args:
            return None

        if any((self.items_properties, self.next_properties)):
            args.update(self._get_response_pagination(op_data))

        if self.next_headers:
            args.update(self._get_header_pagination(op_data))

        return PaginationNames(**args)

    def get_summary_fields(self, op_data: dict[str, Any], pagination: PaginationNames | None) -> list[str]:
        """Return configured summary fields that exist on the response.

        When ``pagination.items_property`` is set, each name is matched against the properties of
        that array's items. Otherwise each name is matched against the top-level response object.
        Names that are absent are omitted. Returns an empty list when nothing is configured or nothing matches.
        """
        if not self.summary_fields:
            return []

        body = self.get_response_body(op_data) or {}
        properties = body.get(OasField.PROPS, {})
        if pagination and pagination.items_property:
            # pull the schema from the items description, and add properties
            items = _get_property_schema(properties, pagination.items_property).get(OasField.ITEMS, {})
            properties = items.get(OasField.PROPS, {})
        elif not isinstance(properties, dict):
            properties = {}

        return [name for name in self.summary_fields if name in properties]

    def condense(self, node: LayoutNode) -> LayoutNode:
        """Condense child layers.

        Replaces children with just one operation with a child that references the grand-child operation.

        The yaml would go from:
        main:
          operations:
            - name: version
              subcommandId: version
        version:
          operations:
            - name: show
              operationId: getVersion

        to a flatter version:
        main:
          operations:
            - name: version
              operationId: getVersion
        """
        condensed = []
        for child in node.children:
            ops = child.operations()
            if len(ops) == 1 and len(child.subcommands()) == 0:
                # use the child's command/name with the grandchild's properties (e.g. pagination, sub-commands)
                ops[0].command = child.command
                condensed.append(ops[0])
            else:
                condensed.append(self.condense(child))

        node.children = condensed
        return node

    def _path_param_count(self, operations: dict[str, Any], op_id: str) -> int | None:
        """Return the number of path parameters for ``op_id``, or None when the operation is unknown."""
        op_data = operations.get(op_id)
        if not op_data:
            return None
        return str(op_data.get(OasField.X_PATH, "")).count("{")

    @staticmethod
    def _command_suffix(op_id: str) -> str | None:
        """Return a dedup suffix when that word is a part of the operationId."""
        tokens = to_tokens(op_id)
        for suffix in COMMAND_SUFFIXES:
            if suffix in tokens:
                return suffix
        return None

    def _rename_unique_path_extreme(
        self,
        ops: list[LayoutNode],
        operations: dict[str, Any],
        command: str,
        *,
        fewest: bool,
    ) -> None:
        """Rename the operation with a unique fewest or most path-parameter count."""
        counts: list[tuple[int, LayoutNode]] = []
        for op in ops:
            count = self._path_param_count(operations, op.identifier)
            if count is None:
                return
            counts.append((count, op))

        extreme = min(count for count, _op in counts) if fewest else max(count for count, _op in counts)
        matches = [op for count, op in counts if count == extreme]
        if len(matches) == 1:
            matches[0].command = command

    def deduplicate(self, node: LayoutNode) -> LayoutNode:
        """Rename duplicate ``show``, ``list``, ``create``, ``update``, ``delete``, and ``set`` commands.

        When a command group has more than one ``show`` operation and no ``list`` operation,
        the ``show`` whose path has the fewest parameters is renamed to ``list``. The rename
        happens only when that fewest count belongs to exactly one operation.

        When a command group has more than one ``list`` operation and no ``show`` operation,
        the ``list`` whose path has the most parameters is renamed to ``show``. The rename
        happens only when that most count belongs to exactly one operation.

        When a command group has more than one ``create``, ``update``, ``delete``, ``set``, ``list``,
        or ``show`` operation, an operation whose ``operationId`` has a part named ``bulk``, ``many``,
        ``one``, or ``all`` is renamed by appending that suffix, such as ``delete-bulk`` or ``create-all``.
        """
        operations = map_operations(self.paths)
        return self._deduplicate(node, operations)

    def _deduplicate(self, node: LayoutNode, operations: dict[str, Any]) -> LayoutNode:
        """Apply duplicate-command renaming to ``node`` and its descendants."""
        for child in node.children:
            if child.children:
                self._deduplicate(child, operations)

        ops = node.operations()
        commands = {op.command for op in ops}

        shows = [op for op in ops if op.command == SHOW]
        if len(shows) > 1 and LIST not in commands:
            self._rename_unique_path_extreme(shows, operations, LIST, fewest=True)

        lists = [op for op in ops if op.command == LIST]
        if len(lists) > 1 and SHOW not in {op.command for op in ops}:
            self._rename_unique_path_extreme(lists, operations, SHOW, fewest=False)

        for command in DEDUP_SUFFIX_COMMANDS:
            matches = [op for op in ops if op.command == command]
            if len(matches) > 1:
                for op in matches:
                    suffix = self._command_suffix(op.identifier)
                    if suffix:
                        op.command = f"{command}-{suffix}"

        node.children = sorted(node.children, key=lambda x: x.command)
        return node

    def generate(self, description: str | None = None) -> LayoutNode:
        """Create a suggested layout for the provided OpenAPI spec."""
        help = self.short_help(description or self.description or DEFAULT_HELP)
        main = LayoutNode(command=DEFAULT_START, identifier=DEFAULT_START, description=help)
        op_count = 0
        skipped = 0

        for path_name, path_data in self.paths.items():
            path_parts = path_to_parts(path_name, self.prefixes)
            commands = self.parts_to_commands(path_parts)

            for method, op_data in path_data.items():
                if not HttpMethod.is_value(method) or not isinstance(op_data, dict):
                    logger.debug(f"Ignoring {path_name} value {method}")
                    continue

                if not self.include_deprecated and self.is_deprecated(op_data):
                    op_id = operation_id(op_data, method, path_name)
                    logger.debug(f"Skipping deprecated operation {op_id}")
                    skipped += 1
                    continue

                start_time = datetime.now(tz=timezone.utc)
                path_node = self.get_or_create_node_with_parents(main, commands)
                op_id = operation_id(op_data, method, path_name)
                logger.debug(f"Processing operation {op_id}")
                op_data.update({OasField.OP_ID.value: op_id})  # set in case it was not
                op_data.update({OasField.X_METHOD.value: method})
                pagination = self.get_pagination(op_data)
                summary_fields = self.get_summary_fields(op_data, pagination)
                command = self.suggest_command(op_data, pagination)
                path_node.children.append(
                    LayoutNode(command=command, identifier=op_id, pagination=pagination, summary_fields=summary_fields)
                )
                # sort the children to match layout linting
                path_node.children = sorted(path_node.children, key=lambda x: x.command)
                elapsed_time = datetime.now(tz=timezone.utc) - start_time

                if self.info_duration < elapsed_time:
                    seconds = elapsed_time.total_seconds()
                    limit = self.info_duration.total_seconds()
                    logger.info(f"Processing {op_id} took {seconds} seconds (more than suggested {limit} seconds)")

                op_count += 1
                if op_count % self.info_count == 0:
                    logger.info(f"Processed {op_count} operations")

        if skipped:
            logger.info(f"Skipped {skipped} deprecated operations")

        # try to condense, then de-duplicate command names
        main = self.deduplicate(self.condense(main))

        # finally, sort the main children
        main.children = sorted(main.children, key=lambda x: x.command)

        return main
