import re

DUPLICATE_ERRORS = """\
ERROR: Duplicate arguments for showPet: pet_id
ERROR: Duplicate arguments for showVet: vet_id
"""
UNKNOWN_ERRORS = """\
ERROR: Unknown parameter type for showPet: pet_id
"""
MISSING_ERRORS = """\
ERROR: Missing path parameter for migratePet: petId
"""

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def plain(text: str) -> str:
    return _ANSI.sub("", text).replace("\r", "")


def read_text(filename: str) -> str:
    with open(filename, "r", encoding="utf-8", newline="\n") as fp:
        return fp.read()
