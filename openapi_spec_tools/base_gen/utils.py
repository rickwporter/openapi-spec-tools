"""Implement some basic utilities used in code generation."""
import re
from typing import Any

SIMPLE_TRANSLATIONS = str.maketrans(
    {
        "\\": r"\\",
        "'": r"\'",
        '"': r"\"",
    },
)
SPECIAL_CHARS = re.compile(r'([^a-zA-Z0-9])+')


def to_snake_case(text: str) -> str:
    """Convert provided text to a_snake_case value."""
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", text)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    return text.lower()


def to_camel_case(text: str) -> str:
    """Convert provided text to aCamelCase value."""
    return re.sub(r'_([a-z])', lambda match: match.group(1).upper(), text)


def to_kebab_case(text: str) -> str:
    """Convert provided text to a-kebab-case value."""
    return to_snake_case(text).replace("_", "-")


def to_tokens(text: str) -> list[str]:
    """Convert provided text to ["a", "list", "of", "strings"]."""
    return [_ for _ in to_snake_case(text).split('_') if _]


def maybe_quoted(item: Any) -> str:
    """Add leading/trailing quotes to an item of type string, otherwise just convert item to a string."""
    if isinstance(item, str):
        return quoted(item)
    if isinstance(item, list):
        if len(item) == 1:
            return maybe_quoted(item[0])
        return "[" + ", ".join(maybe_quoted(i) for i in item) + "]"

    return str(item)


def quoted(s: str) -> str:
    """Double quote the provided string (and escape properly)."""
    return f'"{s.translate(SIMPLE_TRANSLATIONS)}"'


def replace_special(value: str, replacement: str = '_') -> str:
    """Replace the "special" characters with the replacement."""
    _replacement = '' if replacement is None else replacement
    return SPECIAL_CHARS.sub(_replacement, value)


def simple_escape(text: str) -> str:
    """Replace characters that are problematic in simple quoted strings."""
    lines = [_.strip() for _ in text.splitlines() if _.strip()]
    if not lines:
        return ""
    return lines[0].translate(SIMPLE_TRANSLATIONS)


def prepend(obj: dict[str, Any], key: str, value: Any) -> None:
    """Prepend the value into the object/key list of items."""
    items = obj.get(key) or []
    items.insert(0, value)
    obj[key] = items


def set_missing(obj: dict[str, Any], key: str, value: Any) -> None:
    """Set key/value into obj if the key is NOT already in the object."""
    if key not in obj:
        obj[key] = value


def shallow(obj: dict[str, Any], max_len: int = 50) -> str:
    """Convert the obj into a string of just the first level of object."""
    values = []
    for k, v in obj.items():
        if isinstance(v, list):
            item = "[...]"
        elif isinstance(v, dict):
            item = "{...}"
        else:
            item = str(v)
            if len(item) > max_len:
                item = item[:max_len - 3] + "..."
        values.append(f"{k}: {item}")

    return "{" + ", ".join(values) + "}"


def is_case_sensitive(values: list[Any]) -> bool:
    """Determine if the provided values are case-sensitive."""
    native = set(values)
    lower = {str(v).lower() for v in values}
    return len(native) != len(lower)
