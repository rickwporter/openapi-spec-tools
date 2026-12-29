"""Utilties for analyzing and manipulating OpenAPI specifications."""
import json
import re
from copy import deepcopy
from itertools import zip_longest
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

from openapi_spec_tools.core.constants import NULL_TYPES
from openapi_spec_tools.core.logging import get_logger
from openapi_spec_tools.core.types import HttpMethod
from openapi_spec_tools.core.types import OasField

logger = get_logger(__name__)
_STRUCTURAL_SEGMENTS = frozenset({"api", "rest"})
_VERSION_SEGMENT = re.compile(r"^[vV]?\d+(?:[.-]\d+)*$")

def _or(*args) -> Any:
    """Select the first non-None argument.

    Raises the exception if the default is an Exception.
    """
    for a in args:
        if isinstance(a, Exception):
            raise a
        if a is not None:
            return a

    return None


def open_oas(filename: str) -> Any:
    """Open the specified filename, and return the dictionary."""
    path = Path(filename)
    if not path.exists():
        raise FileNotFoundError(filename)

    with open(filename, "r", encoding="utf-8", newline="\n") as fp:
        if filename.endswith('json'):
            return json.load(fp)
        return yaml.safe_load(fp)


def write_oas(filename: str, spec: dict[str, Any], indent: int = 2) -> None:
    """Write the specified spec to the specified file name."""
    with open(filename, "w", encoding="utf-8", newline="\n") as fp:
        if filename.endswith('json'):
            json.dump(spec, fp, indent=indent, sort_keys=True)
            return

        # default to yaml when file extension is not .json
        yaml.dump(spec, fp, indent=indent, sort_keys=True)
        return


def unroll(full_set: dict[str, set[str]], items: set[str]) -> set[str]:
    """Unroll all the references from items.

    The 'full_set' is a mapping of names to references, and the 'items' is
    the initial set of names to look for.

    The return is the set of all items of the referenced from the inputs.
    A name is visited once, so a reference cycle does not recurse forever.

    Example:
    =======
       full_set = {
                    a: {b},
                    b: {c, d},
                    c: {},
                    d: {e},
                    e: {},
                }
        items = {b, c}

       result = {b, c, d, e}

    """

    def _walk(names: set[str], seen: set[str]) -> set[str]:
        """Collect these names and the references they reach."""
        found = set(names)
        for name in names - seen:
            seen.add(name)
            refs = full_set.get(name)
            if refs:
                found.update(_walk(refs, seen))
        return found

    return _walk(set(items), set())


def find_dict_prop(obj: dict[str, Any], prop_name: str) -> set[str]:
    """Get the string values of all the 'prop_name' properties in the 'obj'.

    This works recursively, so it can be used to walk everything in 'obj' (and not just the top level).
    """
    result = set()
    for name, data in obj.items():
        if name == prop_name:
            result.add(data)
        elif isinstance(data, list):
            result.update(find_list_prop(data, prop_name))
        elif isinstance(data, dict):
            result.update(find_dict_prop(data, prop_name))

    return result


def find_list_prop(items: list[Any], prop_name: str) -> set[str]:
    """Get the string values of all the 'prop_name' properties in the list of dictionaries 'items'."""
    result = set()
    for item in items:
        if isinstance(item, dict):
            result.update(find_dict_prop(item, prop_name))

    return result


def shorten_text(text: str, max_len: int = 16) -> str:
    """Shorten 'text' to a maximum length of 'max_len' (including the elipsis)."""
    if len(text) >= max_len:
        text = text[:max_len - 3] + "..."
    return text


def _result_add_message(result: dict[str, Any], keys: set[str], msg: str) -> None:
    """Add the provided message to the result for the provided keys."""
    for k in keys:
        result[k] = msg

    return


def _result_is_none(result: dict[str, Any], key: str, left: Any, right: Any) -> None:
    """Update result with a message if one of the two values is None."""
    if left == right:
        return
    if left is None:
        result[key] = "original is None"
    if right is None:
        result[key] = "updated is None"

    return


def _result_complex_list_diff(result: dict[str, Any], key: str, left: list[Any], right: list[Any]) -> None:
    """Update result with message about differences between lists of complex items."""
    for index, (lvalue, rvalue) in enumerate(zip_longest(left, right)):
        # call into find_diffs to obtain list item object deltas
        vdiff = find_diffs(lvalue, rvalue)
        if vdiff:
            item_key = f"{key}[{index}]"
            result[item_key] = vdiff

    return


def _result_simple_list_diff(result: dict[str, Any], key: str, left: list[Any], right: list[Any]) -> None:
    """Update result with message about differences between lists of simple items."""
    lvalues = set(left)
    rvalues = set(right)
    deltas = []
    added = rvalues - lvalues
    if added:
        deltas.append(f"added {', '.join(sorted(added))}")
    removed = lvalues - rvalues
    if removed:
        deltas.append(f"removed {', '.join(sorted(removed))}")
    if deltas:
        result[key] = "; ".join(deltas)

    return


def find_diffs(lhs: dict[str, Any], rhs: dict[str, Any]) -> dict[str, Any]:
    """Provide a summary of the differences between the left and right hand-side dictionaries.

    Generally, the lefthand side ('lhs') is the original, and the righthand side ('rhs') is
    the updated dictionary. Generally, this tells you which items have been added or removed
    without providing all the details. It recursively walks the pair of dictionaries to provide
    the differences.
    """
    result = {}
    assert isinstance(lhs, dict) and isinstance(rhs, dict)
    lkeys = set(lhs.keys())
    rkeys = set(rhs.keys())

    _result_add_message(result, rkeys - lkeys, "added")
    _result_add_message(result, lkeys - rkeys, "removed")

    common = lkeys & rkeys
    for k in common:
        left = lhs[k]
        right = rhs[k]
        if left is None or right is None:
            # avoids failures due to trying to treat right as dict/list
            _result_is_none(result, k, left, right)
        elif isinstance(left, dict):
            # recursive call to find sub-object deltas
            diffs = find_diffs(left, right)
            if diffs:
                result[k] = diffs
        elif isinstance(left, list) and left and isinstance(left[0], dict):
            if len(left) != len(right):
                result[k] = f"different lengths: {len(left)} != {len(right)}"
            else:
                _result_complex_list_diff(result, k, left, right)
        elif isinstance(left, list) and left:
            _result_simple_list_diff(result, k, left, right)
        elif left != right:
            result[k] = f"{shorten_text(str(left))} != {shorten_text(str(right))}"

    return {k: result[k] for k in sorted(result.keys())}


def count_values(obj: dict[str, Any]) -> int:
    """Recursively walk the 'obj' dictionary to count the simple values (e.g. int, float, bool).

    This is useful for counting the number of differences as determined by 'find_diffs()'.
    """
    total = 0
    for key, value in obj.items():
        if isinstance(value, (str, int, bool, float)):
            total += 1
        elif isinstance(value, dict):
            total += count_values(value)
        elif isinstance(value, (list, set)):
            for item in value:
                if isinstance(item, dict):
                    total += count_values(item)
                else:
                    total += 1
        else:
            raise ValueError(f"Unhandled type {type(value).__name__} for '{key}'")

    return total


def short_ref(full_name: str) -> str:
    """Get the shorter reference name (drops the '#/component')."""
    values = [
        part for part in full_name.split('/')
        if part and part not in ('#', OasField.COMPONENTS.value)
    ]
    return '/'.join(values)


def reference_classname(full_name: str) -> str:
    """Get the class name from a reference (``#/components/schemas/Xxx`` becomes ``Xxx``)."""
    return full_name.rsplit('/', maxsplit=1)[-1]


_SUMMARY_TEXT_LIMIT = 60
_MAX_PROP_NAMES = 5


def _summary_type_name(schema_type: Any) -> str:
    """Return a display name for a schema ``type`` value."""
    if isinstance(schema_type, list):
        return "|".join(str(item) for item in schema_type)
    if schema_type:
        return str(schema_type)
    return ""


def _summary_type_label(model: dict[str, Any]) -> str:
    """Return the type portion of a schema label, including array items and format."""
    schema_type = model.get(OasField.TYPE)
    if schema_type == "array":
        items = model.get(OasField.ITEMS)
        return f"array[{schema_summary(items)}]"

    label = _summary_type_name(schema_type)
    fmt = model.get(OasField.FORMAT)
    if label and isinstance(fmt, str) and fmt:
        return f"{label}({fmt})"
    return label


def _summary_reference(model: dict[str, Any]) -> str:
    """Return the reference class name recorded on ``model``."""
    # NOTE: 'title' is uncommon, but used in "unnamed" properties
    title = model.get(OasField.TITLE)
    if title:
        return title
    reference = model.get(OasField.X_REF) or model.get(OasField.REFS)
    if reference:
        return reference_classname(reference)
    return ""


def _summary_description(model: dict[str, Any]) -> str:
    """Return a quoted description when it can identify an otherwise blank schema."""
    description = model.get(OasField.DESCRIPTION)
    if not isinstance(description, str) or not description.strip():
        return ""
    text = " ".join(description.split())
    if len(text) > _SUMMARY_TEXT_LIMIT:
        text = f"{text[: _SUMMARY_TEXT_LIMIT - 3]}..."
    return f'"{text}"'


def schema_summary(model: dict[str, Any]) -> str:
    """Return a short label describing a schema for debug logs.

    The label includes a reference name, type, and property names when those are present.
    """
    reference = _summary_reference(model)
    if reference:
        return reference

    label = _summary_type_label(model)
    properties = model.get(OasField.PROPS)
    if isinstance(properties, dict) and properties:
        prop_names = [str(name) for name in properties]
        if len(prop_names) > _MAX_PROP_NAMES:
            show_len = _MAX_PROP_NAMES - 2
            remaining = len(prop_names) - show_len
            prop_names = prop_names[:show_len] + [f"+{remaining} more"]
        label += "{" + ", ".join(prop_names) + "}"
    if label:
        return label

    description = _summary_description(model)
    if description:
        return description

    for keyword in (OasField.ALL_OF, OasField.ANY_OF, OasField.ONE_OF):
        nested = model.get(keyword)
        if isinstance(nested, list):
            return f"{keyword.value}[{len(nested)}]"
    return "schema"


def find_references(obj: dict[str, Any]) -> set[str]:
    """Walk the 'obj' dictionary to find all the reference values (e.g. "$ref").

    Local references drop the ``#/components`` prefix. External references are returned
    unchanged so a URL or file path is not rewritten.
    """
    refs = find_dict_prop(obj, OasField.REFS)
    return {short_ref(ref) if ref.startswith("#") else ref for ref in refs}



def model_references(models: dict[str, Any]) -> set[str]:
    """Create a complete map of model names to their references."""
    return {name: find_references(body) for name, body in models.items()}


def model_filter(models: dict[str, Any], references: set[str]) -> dict[str, Any]:
    """Filter the models to those which are referenced.

    Includes direct and indirect references.
    """
    model_ref_map = model_references(models)
    used_models = unroll(model_ref_map, references)

    return {name: models[name] for name in used_models}


def models_referenced_by(models: dict[str, Any], model_name: str) -> set[str]:
    """Find a list of other models which reference the provided model."""
    referenced_by = {}
    for name, body in models.items():
        refs = find_references(body)
        for r in refs:
            curr = referenced_by.get(r, set())
            curr.add(name)
            referenced_by[r] = curr

    return unroll(referenced_by, referenced_by.get(model_name, set()))


def map_models(comonents: dict[str, Any]) -> dict[str, Any]:
    """Flatten the components into a 1 layer map."""
    models = {}
    for component, values in comonents.items():
        for name, data in values.items():
            models[f"{component}/{name}"] = data

    return models


def unmap_models(models: dict[str, Any]) -> dict[str, Any]:
    """Reconstitutes the components section."""
    # re-organize models into sub-sections
    components = {}
    for full_name, model_def in models.items():
        parts = full_name.split('/')
        comp_name = parts[0]
        model_name = parts[1]
        temp = components.get(comp_name, {})
        temp[model_name] = model_def
        components[comp_name] = temp

    return components


def model_full_name(models: dict[str, Any], name: str) -> str | None:
    """Search for a model matching the specified name. The name may be a partial name."""
    if name in models:
        return name

    matches = [k for k in models.keys() if name == k.split('/')[-1]]
    if len(matches) == 1:
        return matches[0]

    return None


def operation_id(op_data: dict[str, Any], method: str, path: str) -> str:
    """Get the operationId.

    If there's an operationId field, it returns that.
    Otherwise, it creates a fake operationId from the method and path.
    """
    op_id = op_data.get(OasField.OP_ID)
    if op_id:
        return op_id

    mod_path = "".join([p[0].upper() + p[1:] for p in path.replace("{", "").replace("}", "").split("/") if p])
    return f"{method.lower()}{mod_path}"


def operation_is_deprecated(op_data: dict[str, Any]) -> bool:
    """Return true when the operation is marked deprecated.

    OpenAPI ``deprecated: true`` and a set ``x-deprecated`` extension both count.
    """
    return bool(op_data.get(OasField.DEPRECATED) or op_data.get(OasField.X_DEPRECATED))


def map_operations(paths: dict[str, Any]) -> dict[str, Any]:
    """Create map of operationId to path data.

    Takes the 'paths' dictionary and transforms into an dictionary with the 'operationId'
    as the key. It puts the path, path paramters, and method into the individual items
    of the new dictionary.

    The resulting map is useful for dealing with operations (e.g. filtering).

    Path-level servers are copied onto operations that do not declare their own, so each
    operation carries the server URL that applies to it. Path item fields other than the
    standard HTTP methods are ignored.

    Example:
    =======

    Input:
    ------
      /v1/pets/{petId}:
        parameters:
        - name: petId
          in: path
          type: string
        get:
          operationId: getPet
          responses:
            '200':
              description: Pet object
              # content omitted for example
        delete:
          operationId: deletePet
          responses:
             '204':
               description: Nothing returned on successful delete

    Output:
    -------
    {
      getPet: {
        operationId: getPet,
        responses: {'200': {description: Pet object}},
        x-method: get,
        x-path: /v1/pets/{petId},
        x-path-params: [{name: petId, in: path, type: string}],
      },
      deletePet: {
        operationId: deletePet,
        responses: {'204': {description: Nothing returned on successful delete}}
        x-method: delete,
        x-path: /v1/pets/{petId},
        x-path-params: [{name: petId, in: path, type: string}],
      },
    }

    """
    result = {}
    for path, path_data in paths.items():
        local_path = deepcopy(path_data)
        path_params = local_path.pop(OasField.PARAMS, None)
        path_servers = local_path.pop(OasField.SERVERS, None)
        for method, op_data in local_path.items():
            if not HttpMethod.is_value(method) or not isinstance(op_data, dict):
                continue
            op_id = operation_id(op_data, method, path)
            op_data[OasField.X_PATH.value] = path
            op_data[OasField.X_PATH_PARAMS.value] = path_params
            op_data[OasField.X_METHOD.value] = method
            if path_servers and OasField.SERVERS not in op_data:
                op_data[OasField.SERVERS.value] = path_servers
            result[op_id] = op_data

    return result


def find_paths(paths: dict[str, Any], search: str | None = None, sub_paths: bool = False) -> dict[str, Any]:
    """Search the 'paths' dictionary for path names including the 'search' string (if provided)."""
    def anon(s: str) -> str:
        return s.lower().rstrip("/")

    result = {}
    needle = None if search is None else anon(search)
    for path, path_data in paths.items():
        if needle:
            name = anon(path)
            if not sub_paths and name != needle:
                continue
            if sub_paths and not name.startswith(needle):
                continue
        result[path] = path_data

    return result


def _path_segments(path: str) -> list[str]:
    """Return the path segments after the host and between slashes.

    A full URL contributes only its path, so the host is not a segment. Empty pieces from a
    leading, trailing, or repeated slash are left out.
    """
    return [part for part in urlparse(path).path.split("/") if part]


def filter_paths(
    paths: dict[str, Any],
    contains: str | None = None,
    starts: str | None = None,
    segment: str | None = None,
) -> dict[str, Any]:
    """Return paths that match every provided filter.

    ``contains`` keeps paths that include the text. ``starts`` keeps paths that begin with
    the text. ``segment`` keeps paths that have a slash-delimited segment equal to the text.
    Segments come from the path after the host. Matching ignores case. With no filters, every
    path is returned.
    """
    contains_text = None if contains is None else contains.lower()
    starts_text = None if starts is None else starts.lower()
    segment_text = None if segment is None else segment.lower()

    result = {}
    for path, path_data in paths.items():
        name = path.lower()
        if contains_text and contains_text not in name:
            continue
        if starts_text and not name.startswith(starts_text):
            continue
        if segment_text and segment_text not in {part.lower() for part in _path_segments(path)}:
            continue
        result[path] = path_data

    return result


def _is_prefix_segment(segment: str) -> bool:
    """Return whether a path segment is a structural or version prefix."""
    return segment.lower() in _STRUCTURAL_SEGMENTS or bool(_VERSION_SEGMENT.match(segment))


def _leading_prefix(path_name: str) -> str | None:
    """Return the leading structural prefix of ``path_name``, if any."""
    taken: list[str] = []
    for segment in path_name.split("/"):
        if not segment or "{" in segment:
            if taken:
                break
            continue
        if not _is_prefix_segment(segment):
            break
        taken.append(segment)
    if not taken:
        return None
    return "/" + "/".join(taken)


def determine_path_prefixes(oas: dict[str, Any]) -> list[str]:
    """Return path prefixes that layout suggestion should ignore.

    Each path contributes its leading ``api``, ``rest``, and version segments,
    such as ``v1``, ``V2``, or ``1``. Resource names stay in the path. Longer prefixes
    are listed first so they match before a shorter overlapping prefix.
    """
    paths = oas.get(OasField.PATHS) or {}
    prefixes = {
        prefix
        for path_name in paths
        if (prefix := _leading_prefix(str(path_name)))
    }
    return sorted(prefixes, key=lambda prefix: (-len(prefix), prefix))


def remove_schema_tags(schema: dict[str, Any]) -> dict[str, Any]:
    """Remove all 'tags' from the output schema.

    Using code generation, the 'tags' values often group operations into different. This will cause
    extra classes to be required for only a handful of operations. For this reason, it can be
    useful to remove the tags to reduce the number of client classes.
    """
    result = deepcopy(schema)  # copy to make non-destructive

    # "tags" are in the operation data -- using a blind dict could cause properties named "tags" to get removed
    paths = result.get(OasField.PATHS, {})
    for path_data in paths.values():
        for op_data in path_data.values():
            # NOTE: parameters are a list, not a dict
            if not isinstance(op_data, dict):
                continue
            op_data.pop(OasField.TAGS, None)

    # plus, there may be top-level tags with a description
    result.pop(OasField.TAGS, None)

    return result


def _is_nullable(prop_data: dict[str, Any]) -> bool:
    """Determine if a property is nullable."""
    # this handles the OAS 3.0 style where it is denoted by a `nullable: true`
    if prop_data.get(OasField.NULLABLE, False):
        return True

    def _includes_null(types: str | list[str]) -> bool:
        if isinstance(types, str) and types in NULL_TYPES:
            return True
        return any(x in types for x in NULL_TYPES)

    # this handles the OAS 3.1 style where the `type` field has a `null` value
    if _includes_null(prop_data.get(OasField.TYPE, [])):
        return True

    # iterate through all the options in anyOf/oneOf
    for tag in [OasField.ANY_OF, OasField.ONE_OF]:
        for item in prop_data.get(tag, []):
            if _includes_null(item.get(OasField.TYPE, [])):
                return True

    return False


def set_nullable_not_required(schema: dict[str, Any]) -> dict[str, Any]:
    """Remove any 'nullable: true' property from the 'required' list.

    Some generated clients have a difficult time distinguishing between a property
    that is 'null', and one that is not present. By removing the property from
    the required list, you can avoid some of these issues.

    Example:
    =======

    Input:
    ------
    Pet:
      type: object
      properties:
        id:
          type: integer
          format: int64
        name:
          type: string
        owner:
          type: string
          nullable: true
      required:
        - id
        - name
        - owner

    Output:
    -------
    Pet:
      type: object
      properties:
        id:
          type: integer
          format: int64
        name:
          type: string
        owner:
          type: string
          nullable: true
      required:
        - id
        - name

    """
    result = deepcopy(schema)

    schemas = result.get(OasField.COMPONENTS, {}).get(OasField.SCHEMAS, {})
    for schema_value in schemas.values():
        required = schema_value.pop(OasField.REQUIRED, None)
        if not required:
            continue
        required = set(required)
        for prop_name, prop_data in schema_value.get(OasField.PROPS, {}).items():
            if _is_nullable(prop_data) and prop_name in required:
                required.remove(prop_name)
        if required:
            schema_value[OasField.REQUIRED.value] = sorted(required)

    return result


def schema_operations_filter(
    schema: dict[str, Any],
    remove: set[str] | None = None,
    allow: set[str] | None = None,
) -> dict[str, Any]:
    """Filter the schema operations to either the 'allow_ops' or those not in the 'remove_ops'.

    This operation also removes unreferenced components and tags. For example, removing a
    'listPets' operation would remove the '#/components/schemas/Pets' object that was only
    used by that operation.
    """
    result = deepcopy(schema)

    op_map = map_operations(result.pop(OasField.PATHS, {}))

    # make sure all operation_names are in the OAS
    if remove:
        missing_ops = remove - op_map.keys()
        if missing_ops:
            raise ValueError(f"schema is missing: {', '.join(missing_ops)}")
    else:
        missing_ops = allow - op_map.keys()
        if missing_ops:
            raise ValueError(f"schema is missing: {', '.join(missing_ops)}")

        # create the list of operations to remove
        remove = op_map.keys() - allow

    # remove the specified operations from the operations map
    for op_name in remove:
        op_map.pop(op_name)

    # reconstruct the paths
    paths = {}
    for op_data in op_map.values():
        path = op_data.pop(OasField.X_PATH)
        params = op_data.pop(OasField.X_PATH_PARAMS, None)
        method = op_data.pop(OasField.X_METHOD)
        orig = paths.get(path, {})
        if params and OasField.PARAMS not in orig:
            orig[OasField.PARAMS.value] = params
        orig[method] = op_data
        paths[path] = orig
    result[OasField.PATHS.value] = paths

    # figure out all the models that are referenced from the remaining operations
    op_refs = find_references(op_map)
    models = map_models(result.pop(OasField.COMPONENTS, {}))
    model_refs = {
        name: find_references(model)
        for name, model in models.items()
    }
    used_models = unroll(model_refs, op_refs)
    models = {
        name: value for name, value in models.items()
        if name in used_models
    }

    result[OasField.COMPONENTS.value] = unmap_models(models)

    # compile a list of tags that are used
    used_tags = set()
    for op_data in op_map.values():
        used_tags.update(set(op_data.get(OasField.TAGS, [])))

    # remove unused tags from top-level schema
    tag_defs = result.pop(OasField.TAGS, None)
    if tag_defs:
        updated_tags = [t for t in tag_defs if t.get(OasField.NAME) in used_tags]
        if updated_tags:
            result[OasField.TAGS.value] = updated_tags

    return result


def map_content_types(schema: dict[str, Any]) -> dict[str, set]:
    """Get map of content-types to operation-id's."""
    content = {}
    for path, path_data in schema.get(OasField.PATHS, {}).items():
        for method, op_data in path_data.items():
            if not HttpMethod.is_value(method) or not isinstance(op_data, dict):
                continue

            op_id = operation_id(op_data, method, path)
            for resp_data in op_data.get(OasField.RESPONSES, {}).values():
                for content_type in resp_data.get(OasField.CONTENT, {}).keys():
                    items = content.get(content_type, set())
                    items.add(op_id)
                    content[content_type] = items

    return content


def remove_property(schema: dict[str, Any], prop_name: str) -> dict[str, Any]:
    """Recursively remove any property matching this name."""
    result = deepcopy(schema)
    if isinstance(result, dict):
        result.pop(prop_name, None)
        dead_keys = set()
        for key, value in result.items():
            if not value:
                continue

            v = remove_property(value, prop_name)
            if not v:
                dead_keys.add(key)
                continue

            result[key] = v

        for key in dead_keys:
            result.pop(key)

    elif isinstance(result, list):
        temp = []
        for item in result:
            if not item:
                temp.append(item)
                continue
            temp.append(remove_property(item, prop_name))
        result = temp

    return result


def add_models(schema: dict[str, Any], models: dict[str, Any]) -> None:
    """Add models to the components portion of the schema.

    ``models`` is grouped the same way ``unmap_models()`` returns it: component
    section, then model name. An existing model with the same name is replaced.
    """
    components = schema.setdefault(OasField.COMPONENTS.value, {})
    for component, values in models.items():
        current = components.setdefault(component, {})
        existing = {name for name in values if name in current}
        if existing:
            logger.warning(f"Overwriting {component} models for {', '.join(existing)}")
        current.update(values)


def replace_references(schema: dict[str, Any], replacements: dict[str, str]) -> None:
    """Replace the $ref keys with the values in the specified schema."""
    def _walk(node: Any) -> None:
        """Update ``$ref`` values found under ``node``."""
        if isinstance(node, dict):
            reference = node.get(OasField.REFS)
            if isinstance(reference, str) and reference in replacements:
                node[OasField.REFS.value] = replacements[reference]
            for value in node.values():
                _walk(value)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(schema)
