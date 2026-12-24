from pathlib import Path

import pytest

from openapi_spec_tools.core.utils import open_oas
from openapi_spec_tools.layout.types import LayoutNode
from openapi_spec_tools.layout.types import PaginationNames
from openapi_spec_tools.layout.types import ReferenceSubcommand
from openapi_spec_tools.layout.utils import check_hardcoded
from openapi_spec_tools.layout.utils import check_pagination_definitions
from openapi_spec_tools.layout.utils import field_to_list
from openapi_spec_tools.layout.utils import file_to_tree
from openapi_spec_tools.layout.utils import find_unreferenced
from openapi_spec_tools.layout.utils import layout_node_to_dict
from openapi_spec_tools.layout.utils import open_layout
from openapi_spec_tools.layout.utils import operation_duplicates
from openapi_spec_tools.layout.utils import operation_order
from openapi_spec_tools.layout.utils import pagination_to_dict
from openapi_spec_tools.layout.utils import parse_extras
from openapi_spec_tools.layout.utils import parse_hardcoded
from openapi_spec_tools.layout.utils import parse_layout_command
from openapi_spec_tools.layout.utils import parse_pagination
from openapi_spec_tools.layout.utils import parse_to_tree
from openapi_spec_tools.layout.utils import path_to_parts
from openapi_spec_tools.layout.utils import remove_deprecated
from openapi_spec_tools.layout.utils import subcommand_extra_properties
from openapi_spec_tools.layout.utils import subcommand_missing_properties
from openapi_spec_tools.layout.utils import subcommand_order
from openapi_spec_tools.layout.utils import subcommand_references
from openapi_spec_tools.layout.utils import write_layout
from tests.constants import DEPRECATED
from tests.constants import PATHS
from tests.constants import X_DEPRECATED
from tests.helpers import asset_filename

OPS = "operations"
DESC = "description"
NAME = "name"
OP_ID = "operationId"
PAGE = "pagination"
SUB_ID = "subcommandId"
REF = "reference"
ONE_OF_MSG = f"{OP_ID}, {SUB_ID}, or {REF}"
HARD = "hardCoded"
VALUE = "value"


def test_open_layout() -> None:
    data = open_layout(asset_filename("layout_pets.yaml"))
    assert data is not None

    with pytest.raises(FileNotFoundError):
        open_layout("no-such-file")


def test_write_layout_round_trip(tmp_path: Path) -> None:
    node = file_to_tree(asset_filename("layout_pets.yaml"))
    written = None
    for name in ("copy.yaml", "copy.yml", "copy.json", "copy.JSON", "copy"):
        filename = str(tmp_path / name)
        write_layout(filename, node)
        loaded = open_layout(filename)
        if written is None:
            written = loaded
        assert loaded == written
        assert file_to_tree(filename).command == "main"


@pytest.mark.parametrize(
    ["filename", "indent", "expected"],
    [
        pytest.param(
            "layout.yaml",
            4,
            """\
main:
    description: Manage pets
    operations:
    -   name: add
        operationId: createPets
    -   name: show
        operationId: showPetById
""",
            id="yaml",
        ),
        pytest.param(
            "layout.yml",
            2,
            """\
main:
  description: Manage pets
  operations:
  - name: add
    operationId: createPets
  - name: show
    operationId: showPetById
""",
            id="yml",
        ),
        pytest.param(
            "layout.json",
            2,
            """\
{
  "main": {
    "description": "Manage pets",
    "operations": [
      {
        "name": "add",
        "operationId": "createPets"
      },
      {
        "name": "show",
        "operationId": "showPetById"
      }
    ]
  }
}""",
            id="json",
        ),
        pytest.param(
            "layout.JSON",
            4,
            """\
{
    "main": {
        "description": "Manage pets",
        "operations": [
            {
                "name": "add",
                "operationId": "createPets"
            },
            {
                "name": "show",
                "operationId": "showPetById"
            }
        ]
    }
}""",
            id="json-indent",
        ),
    ],
)
def test_write_layout_indent(tmp_path: Path, filename: str, indent: int, expected: str) -> None:
    node = LayoutNode(
        command="main",
        identifier="main",
        description="Manage pets",
        children=[
            LayoutNode(command="show", identifier="showPetById"),
            LayoutNode(command="add", identifier="createPets"),
        ],
    )
    path = tmp_path / filename
    write_layout(str(path), node, indent=indent)
    assert path.read_text(encoding="utf-8") == expected
    assert open_layout(str(path))["main"]["description"] == "Manage pets"


@pytest.mark.parametrize(
    ["data", "expected"],
    [
        pytest.param({}, {}, id="empty"),
        pytest.param({"cmd": {}}, {"cmd": f"{DESC}, {OPS}"}, id="all"),
        pytest.param({"cmd": {DESC: "foo"}}, {"cmd": OPS}, id="operations"),
        pytest.param({"cmd": {OPS: []}}, {"cmd": DESC}, id="description"),
        pytest.param(
            {"cmd": {DESC: "foo", OPS: [{NAME: "sub1"}]}},
            {"cmd": f"sub1 {ONE_OF_MSG}"},
            id="op-sub-or-id",
        ),
        pytest.param(
            {"cmd": {DESC: "foo", OPS: [{OP_ID: "bar"}]}},
            {"cmd": "operation[0] name"},
            id="op-name",
        ),
        pytest.param(
            {"cmd": {DESC: "foo", OPS: [{}]}},
            {"cmd": f"operation[0] name, operation[0] {ONE_OF_MSG}"},
            id="op-all",
        ),
        pytest.param(
            {
                "cmd": {DESC: "sna"},
                "prov": {DESC: "foo", OPS: [{NAME: "bar"}]},
                "resp": {DESC: "short", OPS: [{NAME: "blah", OP_ID: "op1"}]},
            },
            {"cmd": OPS, "prov": f"bar {ONE_OF_MSG}"},
            id="many",
        )
    ]
)
def test_missing_properties(data, expected) -> None:
    assert expected == subcommand_missing_properties(data)

@pytest.mark.parametrize(
    ["data", "expected"],
    [
        pytest.param({}, {}, id="empty"),
        pytest.param({"cmd": {DESC: "a"}}, {}, id="none"),
        pytest.param({"cmd": {DESC: "a", "other": 1}}, {"cmd": "other"}, id="cmd-single"),
        pytest.param(
            {"cmd1": {DESC: "a", "other": 1}, "cmd2": {"more": "props"}},
            {"cmd1": "other", "cmd2": "more"},
            id="cmd-double",
        ),
        pytest.param(
            {"cmd": {OPS: [{NAME: "me", "other": 1}]}},
            {"cmd": "me: other"},
            id="op-single",
        ),
        pytest.param(
            {"cmd": {OPS: [{NAME: "me", "myself": 1, "eye": "blue"}]}},
            {"cmd": "me: myself, eye"},
            id="op-multi",
        ),
        pytest.param(
            {"sna": {OPS: [{"foo": "bar"}, {NAME: "a", "extra": "prop"}]}, "foo": {"this": "that"}},
            {"sna": "operation[0]: foo, a: extra", "foo": "this"},
            id="complex",
        ),
    ],
)
def test_extra_properties(data, expected) -> None:
    assert expected == subcommand_extra_properties(data)

@pytest.mark.parametrize(
    ["data", "expected"],
    [
        pytest.param({}, {}, id="empty"),
        pytest.param(
            {"cmd": {OPS: [{NAME: "foo"}, {NAME: "foo"}]}},
            {"cmd": "foo at 0, 1"},
            id="simple",
        ),
        pytest.param(
            {"cmd": {OPS: [
                {NAME: "sna"},
                {NAME: "foo"},
                {NAME: "bar"},
                {NAME: "bar"},
                {NAME: "sna"},
            ]}},
            {"cmd": "bar at 2, 3; sna at 0, 4"},
            id="multiple-one-command",
        ),
        pytest.param(
            {"cmd": {OPS: [
                    {NAME: "sna"},
                    {NAME: "foo"},
                    {NAME: "bar"},
                    {NAME: "bar"},
                    {NAME: "sna"},
            ]}},
            {"cmd": "bar at 2, 3; sna at 0, 4"},
            id="multiple-commands",
        ),
        pytest.param(
            {"cmd": {OPS: [{OP_ID: "op1"}, {NAME: "sna"}, {OP_ID: "op2"}, {NAME: "sna"}]}},
            {"cmd": "sna at 1, 3"},
            id="unnamed",
        )
    ]
)
def test_shadow_operations(data, expected) -> None:
    assert expected == operation_duplicates(data)


@pytest.mark.parametrize(
    ["data", "expected_unused", "expected_missing"],
    [
        pytest.param({}, set(), set(), id="empty"),
        pytest.param(
            {"main": {OPS: [{SUB_ID: "sub1"}, {SUB_ID: "sub2"}]}, "sub2": {}},
            set(),
            {"sub1"},
            id="missing",
        ),
        pytest.param(
            {"main": {OPS: [{SUB_ID: "sub1"}]}, "sub1": {}, "sub2": {} },
            {"sub2"},
            set(),
            id="unused",
        ),
        pytest.param(
            {"main": {OPS: [{SUB_ID: "sub1"}, {SUB_ID: "sub2"}]}, "sub2": {}, "sub3": {}},
            {"sub3"},
            {"sub1"},
            id="both",
        ),
        pytest.param(
            {
                "main": {
                    OPS: [{SUB_ID: "sub1"}, {SUB_ID: "sub2"}, {SUB_ID: "sub4"}, {SUB_ID: "sub5"}]
                },
                "sub2": {},
                "sub3": {},
                "sub4": {},
                "sub6": {},
            },
            {"sub3", "sub6"},
            {"sub1", "sub5"},
            id="multiples",
        ),
    ]
)
def test_subcommand_references(data, expected_unused, expected_missing):
    unused, missing = subcommand_references(data)
    assert (unused, missing) == (expected_unused, expected_missing)


@pytest.mark.parametrize(
    ["data", "field", "expected"],
    [
        pytest.param({}, "foo", [], id="empty"),
        pytest.param({"a": None}, "a", [], id="no-body"),
        pytest.param({"a": []}, "a", [], id="empty-list"),
        pytest.param({"a": [""]}, "a", [], id="list-empty-str"),
        pytest.param({"a": ["2 2", "1 "]}, "a", ["2 2", "1"], id="list-stripped"),
        pytest.param({"a": ""}, "a", [], id="empty-str"),
        pytest.param({"a": "b"}, "a", ["b"], id="str-simple"),
        pytest.param({"a": "c d,  b , "}, "a", ["c d", "b"], id="str-stripped"),
    ]
)
def test_field_list(data, field, expected) -> None:
    assert expected == field_to_list(data, field)


@pytest.mark.parametrize(
    ["data", "allowed", "expected"],
    [
        pytest.param({}, {OP_ID, SUB_ID}, {}, id="empty"),
        pytest.param(
            {OP_ID: "op1", SUB_ID: "sub1", DESC: "desc"},
            {OP_ID, SUB_ID},
            {DESC: "desc"},
            id="remove-fields",
        ),
        pytest.param(
            {"sna": "foo", OP_ID: "op1", "foo": "bar"},
            {OP_ID, SUB_ID},
            {"sna": "foo", "foo": "bar"},
            id="pass",
        ),
        pytest.param({"sna": {"foo": "bar"}, OP_ID: "a"}, {OP_ID, SUB_ID}, {"sna": {"foo": "bar"}}, id="complex"),
    ]
)
def test_parse_extras(data, allowed, expected) -> None:
    assert expected == parse_extras(data, allowed)


@pytest.mark.parametrize(
    ["path", "prefix", "expected"],
    [
        pytest.param("", "", [], id="empty"),
        pytest.param("/foo", "/foo", [], id="only-prefix"),
        pytest.param("/foo", "/foo/foo", ["foo"], id="single-prefix"),
        pytest.param("/foo/{bar}", "/foo", [], id="prefix-id"),
        pytest.param("/sna/foo/{bar}", "/foo", ["sna", "foo"], id="late-prefix"),
        pytest.param("/sna/foo/{bar}/all", "/sna", ["foo", "all"], id="all"),
        pytest.param("/sna/foo/{bar}/all", [], ["sna", "foo", "all"], id="empty-list"),
        pytest.param("/sna/foo/{bar}/all", ["/bar"], ["sna", "foo", "all"], id="no-match"),
        pytest.param("/sna/foo/{bar}/all", ["baz", "/sna", "/bar"], ["foo", "all"], id="one-match"),
        pytest.param("/sna/foo/{bar}/all", ["/sna", "/foo"], ["all"], id="multi-match"),
    ],
)
def test_path_to_parts(path, prefix, expected):
    assert expected == path_to_parts(path, prefix)


@pytest.mark.parametrize(
    ["data", "expected"],
    [
        pytest.param(None, None, id="none"),
        pytest.param({}, None, id="empty"),
        pytest.param({"foo": "bar"}, PaginationNames(), id="no-props"),
        pytest.param(
            {
                "itemProperty": "north",
                "itemStart": "south",
                "nextHeader": "east",
                "nextProperty": "west",
                "pageSize": "up",
                "pageStart": "down",
            },
            PaginationNames(
                page_size="up",
                page_start="down",
                item_start="south",
                items_property="north",
                next_header="east",
                next_property="west",
            ),
            id="all",
        )
    ]
)
def test_parse_pagination(data, expected) -> None:
    assert expected == parse_pagination(data)


@pytest.mark.parametrize(
    ["data", "expected"],
    [
        pytest.param(None, {}, id="none"),
        pytest.param("not a list", {}, id="str"),
        pytest.param({"A": None}, {}, id="dict"),
        pytest.param([], {}, id="empty"),
        pytest.param([{"name": "a", "value": 1}], {"a": 1}, id="simple"),
        pytest.param([{"name": "a", "value": 1}, {"name": "b", "value": True}], {"a": 1, "b": True}, id="multiple"),
        pytest.param(
            [{"value": 1}, {"name": "b"}, {"name": "c", "value": "mystr"}, {"d": 0}],
            {"c": "mystr"},
            id="bad-entries",
        ),
    ]
)
def test_parse_hardcoded(data, expected) -> None:
    assert expected == parse_hardcoded(data)


@pytest.mark.parametrize(
    ["name", "expected"],
    [
        pytest.param("update", {}, id="none"),
        pytest.param("create", {"name": "toulouse"}, id="simple"),
        pytest.param("delete", {"sna": "foo"}, id="errors"),
        pytest.param("examine", {}, id="bad"),
    ]
)
def test_parse_with_hardcoded(name, expected) -> None:
    node = file_to_tree(asset_filename("layout_hardcoded.yaml"))

    item = node.find("pet", name)
    assert expected == item.hardcoded


@pytest.mark.parametrize(
    [NAME, "item", "expected"],
    [
        pytest.param(
            "sna",
            {},
            LayoutNode(
                command="sna",
                identifier="sna",
            ),
            id="empty",
        ),
        pytest.param(
            "sna",
            {
                DESC: "my desc",
                "bugIds": "a, b",
                "summaryFields": ["foo", "bar"],
                "hiddenFields": ["east", "west"],
                "allowedFields": ["patriots", "celtics"],
                "my-party": {"cry": "if i want to"},
                "columns": "a, b, c",
                OP_ID: "op1",
                OPS: [],
            },
            LayoutNode(
                command="sna",
                identifier="sna",
                description="my desc",
                bugs=["a", "b"],
                extra={
                    # NOTE: all extras for parent node
                    'allowedFields': ['patriots', 'celtics'],
                    'columns': 'a, b, c',
                    'hiddenFields': ['east', 'west'],
                    'my-party': {'cry': 'if i want to'},
                    'operationId': 'op1',
                    'summaryFields': ['foo', 'bar'],
                },
            ),
            id="fields",
        ),
        pytest.param(
            "sna",
            {
                OPS: [
                    {NAME: "foo", OP_ID: "op1"}, {NAME: "bar", OP_ID: "op2"}
                ],
            },
            LayoutNode(
                command="sna",
                identifier="sna",
                children=[
                    LayoutNode(command="foo", description="", identifier="op1"),
                    LayoutNode(command="bar", description="", identifier="op2"),
                ],
            ),
            id="sub-ops",
        ),
        pytest.param(
            "sna",
            {
                OPS: [
                    {NAME: "foo", OP_ID: "op1", "hiddenOperation": True},
                    {NAME: "bar", OP_ID: "op2", "hiddenOperation": False},
                    {NAME: "group", SUB_ID: "sub1", "hiddenOperation": True},
                ],
            },
            LayoutNode(
                command="sna",
                identifier="sna",
                children=[
                    LayoutNode(command="foo", description="", identifier="op1", hidden_op=True),
                    LayoutNode(command="bar", description="", identifier="op2"),
                    LayoutNode(
                        command="group",
                        identifier="sub1",
                        description="sub-command desc",
                        hidden_op=True,
                        children=[LayoutNode(command="dazed", identifier="confused")],
                    ),
                ],
            ),
            id="hidden-op",
        ),
        pytest.param(
            "sna",
            {
                OPS: [
                    {NAME: "foo", SUB_ID: "sub1"}, {NAME: "bar", SUB_ID: "sub2"}
                ],
            },
            LayoutNode(
                command="sna",
                identifier="sna",
                children=[
                    LayoutNode(command="foo", identifier="sub1", description="sub-command desc", children=[
                        LayoutNode(command="dazed", identifier="confused"),
                    ]),
                    LayoutNode(command="bar", identifier="sub2", description="more help", bugs=["a", "bc"]),
                ],
            ),
            id="sub-cmds",
        ),
        pytest.param(
            "sna",
            {
                OPS: [
                    {NAME: "foo", SUB_ID: "sub1"}, {NAME: "bar", SUB_ID: "sub2", "bugIds": "x, y"}
                ],
            },
            LayoutNode(
                command="sna",
                identifier="sna",
                children=[
                    LayoutNode(command="foo", identifier="sub1", description="sub-command desc", children=[
                        LayoutNode(command="dazed", identifier="confused"),
                    ]),
                    LayoutNode(command="bar", identifier="sub2", description="more help", bugs=["a", "bc", "x", "y"]),
                ],
            ),
            id="sub-cmd-bug",
        ),
    ],
)
def test_parse_layout_command_basic(name, item, expected) -> None:
    data = {
        "sub1": {
            DESC: "sub-command desc",
            OPS: [{NAME: "dazed", OP_ID: "confused"}]
        },
        "sub2": {
            DESC: "more help",
            "bugIds": "a, bc",
        }
    }
    node = parse_layout_command(data, name, name, item)
    assert expected.__dict__ == node.__dict__


@pytest.mark.parametrize(
    ["start", "expected"],
    [
        pytest.param(
            "top",
            LayoutNode(
                command="top",
                identifier="top",
                description="top level item",
                children=[
                    LayoutNode(
                        command="blah",
                        identifier="command1",
                        children=[
                            LayoutNode(command="foo", identifier="op1"),
                            LayoutNode(command="bar", identifier="op2"),
                        ],
                    ),
                    LayoutNode(
                        command="zey",
                        identifier="command2",
                        description="some help"
                    )
                ]
            ),
            id="top",
        ),
        pytest.param(
            "command2",
            LayoutNode(command="command2", identifier="command2", description="some help"),
            id="command2",
        ),
        pytest.param(
            "command1",
            LayoutNode(
                command="command1",
                identifier="command1",
                children=[
                    LayoutNode(command="foo", identifier="op1"),
                    LayoutNode(command="bar", identifier="op2"),
                ],
            ),
            id="command1",
        )
    ]
)
def test_parse_to_tree_success(start, expected) -> None:
    data = {
        "top": {
            DESC: "top level item",
            OPS: [{NAME: "blah", SUB_ID: "command1"}, {NAME: "zey", SUB_ID: "command2"}]
        },
        "command1": {
            OPS: [{NAME: "foo", OP_ID: "op1"}, {NAME: "bar", OP_ID: "op2"}]
        },
        "command2": {
            DESC: "some help"
        }
    }
    node = parse_to_tree(data, start)
    assert expected == node


def test_parse_to_tree_error() -> None:
    data = {"sna": "foo"}
    with pytest.raises(ValueError, match="No start value found for "):
        parse_to_tree(data, "foo")


@pytest.mark.parametrize(
    ["data", "expected"],
    [
        pytest.param({}, {}, id="empty"),
        pytest.param({"a": None}, {}, id="no-body"),
        pytest.param({"a": {OPS: [{NAME: "C"}, {NAME: "M"}, {NAME: "P"}]}}, {}, id="ordered"),
        pytest.param({"a": {OPS: [{NAME: "A"}, {NAME: "Z"}, {NAME: "F"}]}}, {"a": "A, F, Z"}, id="misordered")
    ]
)
def test_operations_order(data, expected) -> None:
    assert expected == operation_order(data)


@pytest.mark.parametrize(
    ["data", "start", "expected"],
    [
        pytest.param({}, "foo", [], id="empty"),
        pytest.param({"a": {}}, "b", ["First should be b"], id="first"),
        pytest.param({"a": {}, "d": {}, "c": {}}, "a", ["c < d"], id="simple"),
        pytest.param({"a": {}, "d": {}, "c": {}}, "d", ["First should be d", "c < d"], id="first-plus"),
        pytest.param(
            {"a": {}, "c": {}, "b": {}, "m": {}, "n": {}, "o": {}, "l": {}},
            "a",
            ["b < c", "l < o"],
            id="multiple",
        )
    ]
)
def test_subcommand_order(data, start, expected) -> None:
    assert expected == subcommand_order(data, start)


@pytest.mark.parametrize(
    ["data", "expected"],
    [
        pytest.param(
            {"a": {OPS: [{NAME: "foo"}]}},
            {},
            id="no-page",
        ),
        pytest.param(
            {"a": {OPS: [{NAME: "foo", PAGE: {"bar": 1}}]}},
            {"a.foo": "unsupported parameters: bar"},
            id="unsuppoted",
        ),
        pytest.param(
            {"a": {OPS: [{NAME: "foobar", PAGE: {"nextHeader": "Location", "nextProperty": "nextUrl"}}]}},
            {"a.foobar": "cannot have next URL in both header and body property"},
            id="next",
        ),
        pytest.param(
            {"b": {OPS: [{NAME: "snafoo", PAGE: {"itemStart": "offset", "pageStart": "page"}}]}},
            {"b.snafoo": "start can only be specified with page or item parameter"},
            id="page",
        ),
    ]
)
def test_pagination_definitions(data, expected) -> None:
    assert expected == check_pagination_definitions(data)


@pytest.mark.parametrize(
    ["data", "expected"],
    [
        pytest.param(
            {"a": {OPS: [{NAME: "foo"}]}},
            {},
            id="no-hard",
        ),
        pytest.param(
            {"b": {OPS: [{NAME: "foo", HARD: [{NAME: "sna", VALUE: "bar"}]}]}},
            {},
            id="simple",
        ),
        pytest.param(
            {"c": {OPS: [{NAME: "foo", HARD: {NAME: "sna", VALUE: "bar"}}]}},
            {"c.foo": "must be a list of parameter name/values"},
            id="non-list",
        ),
        pytest.param(
            {"d": {OPS: [{NAME: "foo", HARD: ["sna: bar"]}]}},
            {"d.foo": "index#0 must be a dictionary"},
            id="non-dict",
        ),
        pytest.param(
            {"e": {OPS: [{NAME: "foo", HARD: [{NAME: "sna"}, {VALUE: 1}]}]}},
            {"e.foo": "index#0 missing value; index#1 missing name"},
            id="missing",
        ),
        pytest.param(
            {"f": {OPS: [{NAME: "foo", HARD: [{NAME: "sna", VALUE: "foo", "a": 1}]}]}},
            {"f.foo": "index#0 unsupported parameters: a"},
            id="unsupported",
        ),
    ],
)
def test_check_hardcoded(data, expected) -> None:
    assert expected == check_hardcoded(data)


def test_lists() -> None:
    uut = LayoutNode(
        command="top",
        identifier="top",
        description="top level item",
        children=[
            LayoutNode(
                command="blah",
                identifier="command1",
                children=[
                    LayoutNode(command="foo", identifier="op1"),
                    LayoutNode(command="bar", identifier="op2"),
                ],
            ),
            LayoutNode(
                command="zey",
                identifier="command2",
                description="some help",
            )
        ]
    )
    subcommands = uut.subcommands()
    assert 1 == len(subcommands)
    assert "blah" == subcommands[0].command
    operations = uut.operations()
    assert 1 == len(operations)
    assert "zey" == operations[0].command


def test_lists_bugged() -> None:
    uut = LayoutNode(
        command="top",
        identifier="top",
        description="top level item",
        children=[
            LayoutNode(
                command="blah",
                identifier="command1",
                bugs=["456"],
                children=[
                    LayoutNode(command="foo", identifier="op1"),
                    LayoutNode(command="bar", identifier="op2", bugs=["abc"]),
                ],
            ),
            LayoutNode(
                command="zey",
                identifier="command2",
                description="some help",
                bugs=["123"],
            )
        ]
    )

    # test defaults -- ignore bugged
    subcommands = uut.subcommands()
    assert 0 == len(subcommands)
    operations = uut.operations()
    assert 0 == len(operations)

    # test including bugged items
    subcommands = uut.subcommands(include_all=True)
    assert 1 == len(subcommands)
    operations = uut.operations(include_all=True)
    assert 1 == len(operations)


def test_file_to_tree() -> None:
    filename = asset_filename("layout_pets2.yaml")
    tree = file_to_tree(filename)
    assert "main" == tree.command
    assert set({"owners", "pet", "vets"}) == {p.command for p in tree.subcommands()}

    tree = file_to_tree(filename, "owners")
    assert "owners" == tree.command
    assert set() == {p.command for p in tree.subcommands()}


ALL_PAGE_DICT = {
    "itemProperty": "itemProp",
    "itemStart": "item",
    "pageStart": "page",
    "pageSize": "size",
    "nextHeader": "My-header",
    "nextProperty": "nextProp",
}
ITEMS_PAGE_DICT = {
    "itemProperty": "itemProp",
    "itemStart": "item",
}

@pytest.mark.parametrize(
    ["pagination", "expected"],
    [
        pytest.param(
            PaginationNames(
                page_size="size",
                page_start="page",
                item_start="item",
                items_property="itemProp",
                next_property="nextProp",
                next_header="My-header",
            ),
            ALL_PAGE_DICT,
            id="all",
        ),
        pytest.param(
            PaginationNames(item_start="item", items_property="itemProp"),
            ITEMS_PAGE_DICT,
            id="items",
        ),
    ]
)
def test_pagination_to_dict(pagination, expected):
    actual = pagination_to_dict(pagination)
    assert expected == actual


def test_layout_node_to_dict():
    node = LayoutNode(
        command="parent",
        identifier="this_is_it",
        description="summary",
        children=[
            LayoutNode(
                command="child3",
                identifier="more_ops",
                bugs=["mosquito", "spider"],
                hidden_fields=["peekaboo"],
                hidden_op=True,
                summary_fields=["brief", "short"],
                allowed_fields=["a", "b", "c"],
                display_columns=["west", "east"]
            ),
            LayoutNode(command="child1", identifier="my_child", pagination=PaginationNames(page_size="page")),
            LayoutNode(command="child2", identifier="another_op", ignore=True),
            LayoutNode(command="child4", identifier="with_hardcoded", hardcoded={"c": True, "x": "y", "a": 1}),
            LayoutNode(
                command="child5",
                identifier=None,
                reference=ReferenceSubcommand(package="other.pkg", app_name="application"),
            ),
        ]
    )
    actual = layout_node_to_dict(node)
    assert actual == {
        "this_is_it": {
            "description": "summary",
            "operations": [
                {
                    "name": "child1",
                    "operationId": "my_child",
                    "pagination": {"pageSize": "page"},
                },
                {
                    "name": "child2",
                    "operationId": "another_op",
                    "ignore": True,
                },
                {
                    "name": "child3",
                    "operationId": "more_ops",
                    "bugIds": ["mosquito", "spider"],
                    "hiddenOperation": True,
                    "allowedFields": ["a", "b", "c"],
                    "hiddenFields": ["peekaboo"],
                    "summaryFields": ["brief", "short"],
                    "columns": ["west", "east"],
                },
                {
                    "hardCoded": {"a": 1, "c": True, "x": "y"},
                    "name": "child4",
                    "operationId": "with_hardcoded",
                },
                {
                    "name": "child5",
                    "reference": {"package": "other.pkg", "appName": "application"},
                },
            ]
        }
    }


@pytest.mark.parametrize(
    ["layout_file", "oas_file", "expected_keys"],
    [
        pytest.param("layout_pets.yaml", "pet.yaml", [], id="empty"),
        pytest.param(
            "layout_pets.yaml",
            "pets_and_vets.yaml",
            [
                'createOwner',
                'deleteOwner',
                'updateOwner',
                'listOwnerPets',
                'checkPetBloodPressure',
                'checkPetHeartRate',
                'appVersion',
                'createVet',
                'deleteVet',
            ],
            id="multiple",
        ),
        pytest.param(
            "layout_pets2.yaml",
            "pets_and_vets.yaml",
            ['listPets', 'appVersion'],
            id="deeper",
        ),
        pytest.param(
            "layout_pets3.yaml",
            "pets_and_vets.yaml",
            ['listPets', 'appVersion'],
            id="bugged",
        )
    ]
)
def test_find_unreferenced(layout_file, oas_file, expected_keys):
    tree = file_to_tree(asset_filename(layout_file))
    oas = open_oas(asset_filename(oas_file))
    unreferenced = find_unreferenced(tree, oas)
    assert set(expected_keys) == unreferenced.keys()


def test_find_unreferenced_deprecated():
    tree = LayoutNode(
        command="main",
        identifier="main",
        description="Manage pets",
        children=[LayoutNode(command="list", identifier="listPets")],
    )
    oas = {
        PATHS: {
            "/pets": {
                "get": {OP_ID: "listPets"},
                "delete": {OP_ID: "deletePets", DEPRECATED: True},
            },
            "/legacy": {
                "get": {OP_ID: "getLegacy", DEPRECATED: True},
                "post": {OP_ID: "createLegacy", X_DEPRECATED: "1.2.3"},
            },
            "/owners": {
                "get": {OP_ID: "listOwners"},
                "delete": {OP_ID: "deleteOwners", X_DEPRECATED: ""},
            },
        },
    }

    assert set(find_unreferenced(tree, oas)) == {"listOwners", "deleteOwners"}
    assert set(find_unreferenced(tree, oas, include_deprecated=True)) == {
        "deletePets",
        "getLegacy",
        "createLegacy",
        "listOwners",
        "deleteOwners",
    }


def test_remove_deprecated_unchanged():
    child = LayoutNode(command="list", identifier="listPets")
    group = LayoutNode(command="pets", identifier="pets", description="Pets", children=[child])
    node = LayoutNode(command="main", identifier="main", children=[group])
    oas = {PATHS: {"/pets": {"get": {OP_ID: "listPets"}}}}

    updated, removed = remove_deprecated(node, oas)

    assert updated is node
    assert removed == []
    assert group.children == [child]


def test_remove_deprecated():
    list_pets = LayoutNode(
        command="list",
        identifier="listPets",
        pagination=PaginationNames(page_size="limit"),
    )
    node = LayoutNode(
        command="main",
        identifier="main",
        description="Manage pets",
        children=[
            list_pets,
            LayoutNode(command="delete", identifier="deletePets", ignore=True, bugs=["bug-1"]),
            LayoutNode(command="gone", identifier="notInSpec"),
            LayoutNode(command="empty", identifier="unused"),
            LayoutNode(command="ext", identifier="deletePets", reference=ReferenceSubcommand(package="other.pkg")),
            LayoutNode(
                command="pets",
                identifier="deletePets",
                description="Pets",
                children=[
                    LayoutNode(command="show", identifier="showPet"),
                    LayoutNode(command="old", identifier="oldPet"),
                ],
            ),
            LayoutNode(
                command="legacy",
                identifier="legacy",
                description="Old commands",
                children=[
                    LayoutNode(command="get", identifier="getLegacy"),
                    LayoutNode(command="create", identifier="createLegacy"),
                    LayoutNode(
                        command="archive",
                        identifier="archive",
                        children=[LayoutNode(command="also", identifier="alsoOld")],
                    ),
                ],
            ),
            LayoutNode(
                command="owners",
                identifier="owners",
                children=[LayoutNode(command="list", identifier="listOwners")],
            ),
        ],
    )
    original_ids = [child.identifier for child in node.children]
    oas = {
        PATHS: {
            "/pets": {
                "get": {OP_ID: "listPets"},
                "delete": {OP_ID: "deletePets", DEPRECATED: True},
            },
            "/pets/{petId}": {
                "get": {OP_ID: "showPet"},
                "delete": {OP_ID: "oldPet", X_DEPRECATED: "1.2.3"},
            },
            "/legacy": {
                "get": {OP_ID: "getLegacy", DEPRECATED: True},
                "post": {OP_ID: "createLegacy", X_DEPRECATED: "2.0"},
                "delete": {OP_ID: "alsoOld", DEPRECATED: True},
            },
            "/owners": {
                "get": {OP_ID: "listOwners", X_DEPRECATED: ""},
            },
        },
    }

    updated, removed = remove_deprecated(node, oas)

    assert removed == ["deletePets", "oldPet", "getLegacy", "createLegacy", "alsoOld"]
    assert updated is not node
    assert updated.description == "Manage pets"
    assert [child.identifier for child in node.children] == original_ids
    assert [child.command for child in updated.children] == ["list", "gone", "empty", "ext", "pets", "owners"]
    assert updated.children[0].pagination.page_size == "limit"
    assert updated.find("pets").description == "Pets"
    assert [child.identifier for child in updated.find("pets").children] == ["showPet"]
    assert updated.find("legacy") is None
    assert updated.find("archive") is None
    assert [child.identifier for child in updated.find("owners").children] == ["listOwners"]
    assert updated.find("ext").reference.package == "other.pkg"


def test_remove_deprecated_clears_root_children():
    node = LayoutNode(
        command="main",
        identifier="main",
        description="Manage pets",
        children=[LayoutNode(command="delete", identifier="deletePets")],
    )
    oas = {PATHS: {"/pets": {"delete": {OP_ID: "deletePets", DEPRECATED: True}}}}

    updated, removed = remove_deprecated(node, oas)

    assert removed == ["deletePets"]
    assert updated.children == []
    assert updated.description == "Manage pets"
    assert updated is not node
    assert node.children
