"""Collection of functions for working the layout files."""
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from openapi_spec_tools.core import OasField
from openapi_spec_tools.core import map_operations
from openapi_spec_tools.core import operation_is_deprecated
from openapi_spec_tools.layout.types import CommandField
from openapi_spec_tools.layout.types import HardcodedField
from openapi_spec_tools.layout.types import LayoutNode
from openapi_spec_tools.layout.types import OperationField
from openapi_spec_tools.layout.types import PaginationField
from openapi_spec_tools.layout.types import PaginationNames
from openapi_spec_tools.layout.types import ReferenceField
from openapi_spec_tools.layout.types import ReferenceSubcommand

DEFAULT_START = "main"
ONE_OF = [OperationField.OP_ID, OperationField.SUB_ID, OperationField.REFERENCE]
MISSING_ONE_OF = ", ".join(v.value for v in ONE_OF[:-1]) + f", or {ONE_OF[-1].value}"


def _is_json(filename: str) -> bool:
    """Return whether the filename should be read and written as JSON."""
    return Path(filename).suffix.lower() == ".json"


def open_layout(filename: str) -> Any:
    """Open the specified filename, and return the dictionary.

    A ``.json`` suffix is read as JSON. Any other name is read as YAML.
    """
    file = Path(filename)
    if not file.exists():
        raise FileNotFoundError(filename)

    with open(filename, "r", encoding="utf-8", newline="\n") as fp:
        if _is_json(filename):
            return json.load(fp)
        return yaml.safe_load(fp)


def field_to_list(data: dict[str, Any], field: str) -> list[str]:
    """Get the field value and turns CSV text into a list."""
    value = data.get(field)
    if not value:
        return []

    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]

    return [
        i.strip()
        for i in str(value).split(",")
        if i.strip()
    ]


def parse_extras(data: dict[str, Any], allowed: set[str]) -> dict[str, Any]:
    """Pass through extra user data -- ignore the keys already in the LayoutFields."""
    return {k: v for k, v in data.items() if k not in allowed}


def path_to_parts(path_name: str, prefixes: str | list[str]) -> list[str]:
    """Break the path string into parts, and removes the parameterized values."""
    _prefixes = prefixes if isinstance(prefixes, list) else [prefixes]
    shortened = path_name
    for pref in _prefixes:
        shortened = shortened if not shortened.startswith(pref) else shortened.replace(pref, "", 1)
    parts = [
        item.strip()
        for item in shortened.split('/')
        if item.strip() and '{' not in item  # ignore parameters
    ]
    return parts


def parse_pagination(data: dict[str, Any] | None) -> PaginationNames | None:
    """Parse the data into pagination parameters."""
    if not data:
        return None

    return PaginationNames(
        page_size=data.get(PaginationField.PAGE_SIZE),
        page_start=data.get(PaginationField.PAGE_START),
        item_start=data.get(PaginationField.ITEM_START),
        items_property=data.get(PaginationField.ITEM_PROP),
        next_header=data.get(PaginationField.NEXT_HEADER),
        next_property=data.get(PaginationField.NEXT_PROP)
    )


def parse_reference(data: dict[str, Any] | None) -> ReferenceSubcommand | None:
    """Parse the data into a reference object."""
    if not data:
        return None

    return ReferenceSubcommand(
        package=data.get(ReferenceField.PACKAGE),
        app_name=data.get(ReferenceField.APP_NAME) or "app",
    )


def parse_hardcoded(data: dict[str, Any] | None) -> dict[str, Any]:
    """Parse the data into dictionary of name to value."""
    if not data:
        return {}

    if not isinstance(data, list):
        return {}

    result = {}
    for item in data:
        name = item.get(HardcodedField.NAME)
        value = item.get(HardcodedField.VALUE)
        if name and value is not None:
            result[name] = value

    return result


def parse_layout_operation(data: dict[str, Any], identifier: str, command: str, item: dict[str, Any]) -> LayoutNode:
    """Convert a leaf node into a LayoutNode."""
    summary_fields = field_to_list(item, OperationField.SUMMARY_FIELDS)
    hidden_fields = field_to_list(item, OperationField.HIDDEN_FIELDS)
    hidden_op = bool(item.get(OperationField.HIDDEN_OP, False))
    allowed_fields = field_to_list(item, OperationField.ALLOWED_FIELDS)
    columns = field_to_list(item, OperationField.COLUMNS)
    pagination = parse_pagination(item.get(OperationField.PAGINATION))
    ignore = item.get(OperationField.IGNORE)
    reference = parse_reference(item.get(OperationField.REFERENCE))
    hardcoded = parse_hardcoded(item.get(OperationField.HARDCODED))
    bugs = field_to_list(item, OperationField.BUG_IDS)
    extra = parse_extras(item, OperationField.values())

    return LayoutNode(
        command=command,
        identifier=identifier,
        description="",
        bugs=bugs,
        summary_fields=summary_fields,
        hidden_fields=hidden_fields,
        hidden_op=hidden_op,
        allowed_fields=allowed_fields,
        display_columns=columns,
        extra=extra,
        pagination=pagination,
        ignore=ignore,
        reference=reference,
        hardcoded=hardcoded,
    )


def parse_layout_command(data: dict[str, Any], identifier: str, command: str, item: dict[str, Any]) -> LayoutNode:
    """Recursively convert elements from data to LayoutNodes."""
    description = item.get(CommandField.DESCRIPTION, "")
    # identifier = item.get(LayoutField.OP_ID) or identifier
    # parse bugs and summary fields into a list
    bugs = field_to_list(item, CommandField.BUG_IDS)
    extra = parse_extras(item, CommandField.values())

    children = []
    for op_data in item.get(CommandField.OPERATIONS, []):
        op_name = op_data.get(OperationField.NAME)
        sub_id = op_data.get(OperationField.SUB_ID)
        if sub_id:
            # recursively go through this
            subcommand = parse_layout_command(data, sub_id, op_name, data.get(sub_id, {}))
            subcommand.bugs.extend(field_to_list(op_data, CommandField.BUG_IDS))
            subcommand.hidden_op = bool(op_data.get(OperationField.HIDDEN_OP, False))
            children.append(subcommand)
            continue

        # use the current op-data to create a node -- it will be short
        op_id = op_data.get(OperationField.OP_ID)
        children.append(parse_layout_operation(data, op_id, op_name, op_data))

    return LayoutNode(
        command=command,
        identifier=identifier,
        description=description,
        bugs=bugs,
        extra=extra,
        children=children,
    )


def parse_to_tree(data: dict[str, Any], start: str = DEFAULT_START) -> LayoutNode:
    """Put the data into a tree structure starting at start."""
    top = data.get(start, {})
    if not top:
        raise ValueError(f"No start value found for '{start}'")

    return parse_layout_command(data, start, start, top)


def subcommand_missing_properties(data: dict[str, Any]) -> dict[str, str]:
    """Look for missing properties in the sub-commands."""
    errors = {}
    for sub_name, _sub_data in data.items():
        sub_data = deepcopy(_sub_data or {})
        missing = []

        # check top-level fields
        for k in CommandField.required():
            if k not in sub_data:
                missing.append(k)

        # check each operations
        for index, op_data in enumerate(sub_data.get(CommandField.OPERATIONS, [])):
            identifier = op_data.get(OperationField.NAME) or f"operation[{index}]"
            if OperationField.NAME not in op_data:
                missing.append(f"{identifier} {OperationField.NAME.value}")
            if not any(p in op_data for p in ONE_OF):
                missing.append(f"{identifier} {MISSING_ONE_OF}")

        if missing:
            errors[sub_name] = ", ".join(missing)

    return errors


def subcommand_extra_properties(data: dict[str, Any]) -> dict[str, str]:
    """Look for missing properties in the sub-commands."""
    errors = {}
    commands = CommandField.values()
    operations = OperationField.values()
    for sub_name, _sub_data in data.items():
        sub_data = deepcopy(_sub_data or {})
        extra = []

        # check top-level fields
        extra.extend([k for k in sub_data.keys() if k not in commands])

        # check each operations
        for index, op_data in enumerate(sub_data.get(CommandField.OPERATIONS, [])):
            op_extra = [k for k in op_data.keys() if k not in operations]
            if op_extra:
                identifier = op_data.get(OperationField.NAME) or f"operation[{index}]"
                extra.append(f"{identifier}: {', '.join(op_extra)}")

        if extra:
            errors[sub_name] = ", ".join(extra)

    return errors


def operation_duplicates(data: dict[str, Any]) -> dict[str, Any]:
    """Look for command operations with redundant names (within each command)."""
    errors = {}

    for sub_name, _sub_data in data.items():
        # check each operations
        values = {}
        sub_data = deepcopy(_sub_data or {})
        for index, op_data in enumerate(sub_data.get(CommandField.OPERATIONS, [])):
            name = op_data.get(OperationField.NAME)
            if not name:
                continue

            values.setdefault(name, []).append(index)

        multiples = []
        for name, indices in values.items():
            if len(indices) > 1:
                multiples.append(f"{name} at {', '.join([str(x) for x in indices])}")

        if multiples:
            errors[sub_name] = "; ".join(sorted(multiples))

    return errors


def operation_order(data: dict[str, Any]) -> dict[str, Any]:
    """Check the operations order for each subcommand."""
    errors = {}

    for sub_name, _sub_data in data.items():
        sub_data = deepcopy(_sub_data or {})
        op_names = [op.get(OperationField.NAME) for op in sub_data.get(CommandField.OPERATIONS, [])]
        if op_names != sorted(op_names):
            errors[sub_name] = ", ".join(sorted(op_names))

    return errors


def subcommand_references(data: dict[str, Any], start: str = DEFAULT_START) -> tuple[set[str], set[str]]:
    """Find missing and unused subcommand refeferences."""
    referenced = set()
    for _sub_data in data.values():
        sub_data = deepcopy(_sub_data or {})
        refs = [
            op.get(OperationField.SUB_ID)
            for op in sub_data.get(CommandField.OPERATIONS, [])
            if op.get(OperationField.SUB_ID)
        ]
        referenced.update(refs)

    names = set(data.keys())
    unused = names - referenced - {start}
    missing = referenced - names

    return unused, missing


def subcommand_order(data: dict[str, Any], start: str = DEFAULT_START) -> list[str]:
    """Check the order of the sub-commands."""
    misordered = []
    names = list(data.keys())
    if not names:
        return misordered

    if names[0] != start:
        misordered.append(f"First should be {start}")
    else:
        # the remainer of the list
        names = names[1:]

    if len(names) < 2:  # noqa: PLR2004
        return misordered

    # start by populating the last
    last = names[0]
    names = names[1:]

    for sub_name in names:
        if sub_name < last:
            misordered.append(f"{sub_name} < {last}")
        last = sub_name

    return misordered


def check_pagination_definitions(data: dict[str, Any]) -> dict[str, str]:
    """Check for issues with the pagnination parameters that would potentially cause confusion."""
    errors = {}

    for sub_name, _sub_data in data.items():
        sub_data = deepcopy(_sub_data or {})
        for op in sub_data.get(CommandField.OPERATIONS, []):
            page_params = op.get(OperationField.PAGINATION)
            if not page_params:
                continue

            reasons = []

            extra_keys = [k for k in page_params.keys() if not PaginationField.contains(k)]
            if extra_keys:
                reasons.append(f"unsupported parameters: {', '.join(extra_keys)}")
            if page_params.get(PaginationField.NEXT_HEADER) and page_params.get(PaginationField.NEXT_PROP):
                reasons.append("cannot have next URL in both header and body property")
            if page_params.get(PaginationField.ITEM_START) and page_params.get(PaginationField.PAGE_START):
                reasons.append("start can only be specified with page or item parameter")

            if reasons:
                full_name = f"{sub_name}.{op.get(OperationField.NAME)}"
                errors[full_name] = '; '.join(reasons)

    return errors


def check_hardcoded(data: dict[str, Any]) -> dict[str, str]:
    """Check for issues within the hardcoded parameters."""
    errors = {}
    required_values = (HardcodedField.NAME.value, HardcodedField.VALUE.value)
    all_values = (HardcodedField.NAME.value, HardcodedField.VALUE.value)

    for sub_name, _sub_data in data.items():
        sub_data = _sub_data or {}
        for op_data in sub_data.get(CommandField.OPERATIONS, []):
            hard_params = op_data.get(OperationField.HARDCODED)
            if not hard_params:
                continue

            full_name = f"{sub_name}.{op_data.get(OperationField.NAME)}"
            if not isinstance(hard_params, list):
                errors[full_name] = "must be a list of parameter name/values"
                continue

            reasons = []
            for index, item in enumerate(hard_params):
                if not isinstance(item, dict):
                    reasons.append(f"index#{index} must be a dictionary")
                    continue
                missing = {key for key in required_values if key not in item}
                if missing:
                    reasons.append(f"index#{index} missing {', '.join(missing)}")
                extra_keys = [k for k in item.keys() if k not in all_values]
                if extra_keys:
                    reasons.append(f"index#{index} unsupported parameters: {', '.join(extra_keys)}")

            if reasons:
                errors[full_name] = '; '.join(reasons)

    return errors


def file_to_tree(filename: str, start: str = DEFAULT_START) -> LayoutNode:
    """Open filename and parse to a LayoutNode tree."""
    data = open_layout(filename)
    return parse_to_tree(data, start)


def pagination_to_dict(pagination: PaginationNames) -> dict[str, Any]:
    """Convert the PaginationNames to a dictionary for output."""
    result = {}
    if pagination.items_property:
        result[PaginationField.ITEM_PROP.value] = pagination.items_property
    if pagination.item_start:
        result[PaginationField.ITEM_START.value] = pagination.item_start
    if pagination.page_start:
        result[PaginationField.PAGE_START.value] = pagination.page_start
    if pagination.page_size:
        result[PaginationField.PAGE_SIZE.value] = pagination.page_size
    if pagination.next_header:
        result[PaginationField.NEXT_HEADER.value] = pagination.next_header
    if pagination.next_property:
        result[PaginationField.NEXT_PROP.value] = pagination.next_property

    return result


def reference_to_dict(reference: ReferenceSubcommand) -> dict[str, Any]:
    """Convert the ReferenceSubcommand to a dictionary for output."""
    return {
        ReferenceField.PACKAGE.value: reference.package,
        ReferenceField.APP_NAME.value: reference.app_name,
    }


def _operation_data(child: LayoutNode) -> dict[str, Any]:
    """Convert one child node into a layout operation mapping."""
    flavor = OperationField.OP_ID.value if not child.children else OperationField.SUB_ID.value
    op_data = {
        OperationField.NAME.value: child.command,
    }
    if not child.reference:
        op_data[flavor] = child.identifier
    if child.ignore:
        op_data[OperationField.IGNORE.value] = True
    if child.bugs:
        op_data[CommandField.BUG_IDS.value] = child.bugs
    if child.allowed_fields:
        op_data[OperationField.ALLOWED_FIELDS.value] = child.allowed_fields
    if child.hidden_op:
        op_data[OperationField.HIDDEN_OP.value] = True
    if child.hidden_fields:
        op_data[OperationField.HIDDEN_FIELDS.value] = child.hidden_fields
    if child.summary_fields:
        op_data[OperationField.SUMMARY_FIELDS.value] = child.summary_fields
    if child.display_columns:
        op_data[OperationField.COLUMNS.value] = child.display_columns
    if child.pagination:
        op_data[OperationField.PAGINATION.value] = pagination_to_dict(child.pagination)
    if child.reference:
        op_data[OperationField.REFERENCE.value] = reference_to_dict(child.reference)
    if child.hardcoded:
        op_data[OperationField.HARDCODED.value] = dict(sorted(child.hardcoded.items()))
    return op_data


def layout_node_to_dict(node: LayoutNode) -> dict[str, Any]:
    """Convert LayoutNode to a dictionary for output."""
    operations = []
    for child in sorted(node.children, key=lambda x: x.command):
        operations.append(_operation_data(child))

    result = {
        node.identifier: {
            CommandField.DESCRIPTION.value: node.description,
            CommandField.OPERATIONS.value: operations,
        },
    }

    # recursively generate sections for sub-commands
    sorted_subcommands = sorted(node.subcommands(include_all=True), key=lambda x: x.identifier)
    for child in sorted_subcommands:
        result.update(layout_node_to_dict(child))

    return result


def write_layout(filename: str, node: LayoutNode, indent: int = 4):
    """Write the text from the node to the specified file.

    A ``.json`` suffix writes JSON. Any other name writes YAML.
    """
    with open(filename, "w", encoding="utf-8", newline="\n") as fp:
        node_dict = layout_node_to_dict(node)

        # make sure the items stay in order with main first
        main_name = list(node_dict.keys())[0]
        result = {main_name: node_dict.pop(main_name)}
        result.update(sorted(node_dict.items()))
        if _is_json(filename):
            json.dump(result, fp, indent=indent, sort_keys=False)
            return

        yaml.dump(result, fp, line_break="\n", indent=indent, sort_keys=False)


def find_unreferenced(
    node: LayoutNode,
    oas: dict[str, Any],
    include_deprecated: bool = False,
) -> dict[str, Any]:
    """Find the operations in the OAS that are not referenced by the commands.

    Deprecated operations are omitted unless ``include_deprecated`` is true.
    """
    def _find_operations(_node: LayoutNode) -> set[str]:
        """Recursively find all the operations for this node and its children."""
        current = set()
        for op in _node.operations(include_all=True):
            current.add(op.identifier)
        for child in _node.subcommands(include_all=True):
            current.update(_find_operations(child))
        return current

    referenced = _find_operations(node)
    ops = map_operations(oas.get(OasField.PATHS))
    return {
        op_id: op_data
        for op_id, op_data in ops.items()
        if op_id not in referenced and (include_deprecated or not operation_is_deprecated(op_data))
    }


def remove_deprecated(node: LayoutNode, oas: dict[str, Any]) -> tuple[LayoutNode, list[str]]:
    """Remove nodes whose OpenAPI operation is deprecated.

    A leaf is removed when its identifier is an operation with ``deprecated: true`` or a set
    ``x-deprecated`` value. Command groups left without children are removed. The root is kept.
    Operations missing from the specification stay in the layout.

    Returns the updated tree and the removed operation ids, in tree order.
    """
    operations = map_operations(oas.get(OasField.PATHS))
    removed: list[str] = []

    def _prune(current: LayoutNode) -> LayoutNode:
        """Return ``current`` without deprecated operations or empty command groups."""
        kept: list[LayoutNode] = []
        for child in current.children:
            if child.children:
                pruned = _prune(child)
                if pruned.children:
                    kept.append(pruned)
                continue

            if child.reference:
                kept.append(child)
                continue

            op_data = operations.get(child.identifier)
            if op_data and operation_is_deprecated(op_data):
                removed.append(child.identifier)
                continue

            kept.append(child)

        if kept == current.children:
            return current
        return current.model_copy(update={"children": kept})

    return _prune(node), removed

