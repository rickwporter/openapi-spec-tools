from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest

from openapi_spec_tools.base_gen.config import ErrorHandling
from openapi_spec_tools.base_gen.exceptions import CodeGeneration
from openapi_spec_tools.cli_gen.cli_generator import CliGenerator
from openapi_spec_tools.cli_gen.config import CliConfig
from openapi_spec_tools.core.utils import map_operations
from openapi_spec_tools.core.utils import open_oas
from openapi_spec_tools.layout.types import LayoutNode
from openapi_spec_tools.layout.types import PaginationNames
from openapi_spec_tools.layout.types import ReferenceSubcommand
from openapi_spec_tools.layout.utils import file_to_tree
from tests.constants import DESC
from tests.constants import OP_ID
from tests.constants import PATHS
from tests.constants import RESPONSES
from tests.constants import SERVERS
from tests.constants import SUM
from tests.constants import URL
from tests.constants import X_DEPRECATED
from tests.helpers import asset_filename

S1 = '\n    '
S2 = f"{S1}    "


def test_cli_config():
    defaults = CliGenerator(package_name="cli_package", oas={})
    assert defaults.raw_body is True
    assert defaults.no_arg_help is True
    assert defaults.hide_deprecated is True

    config = CliConfig(
        package_name="cli_package",
        raw_body=False,
        no_arg_help=False,
        hide_deprecated=False,
    )
    configured = CliGenerator({}, config=config)
    assert configured.raw_body is False
    assert configured.no_arg_help is False
    assert configured.hide_deprecated is False

    overridden = CliGenerator(
        {},
        config=config,
        raw_body=True,
        no_arg_help=True,
        hide_deprecated=True,
    )
    assert overridden.raw_body is True
    assert overridden.no_arg_help is True
    assert overridden.hide_deprecated is True


def test_standard_imports():
    uut = CliGenerator(package_name="cli_package", oas={})
    annotated = "from typing import Annotated  # noqa: F401"
    requests = "from cli_package import _requests as _r"

    text = uut.standard_imports(operations=True)
    assert "import typer" in text
    assert annotated in text
    assert requests in text
    assert "from cli_package import _constants as _c" in text

    text = uut.standard_imports(operations=False)
    assert "import typer" in text
    assert annotated not in text
    assert requests not in text
    assert "_constants" not in text
    assert "_json" not in text

    text = uut.standard_imports(operations=True, include_json=True)
    assert "from cli_package import _json as _j" in text
    assert text.index("import _exceptions") < text.index("import _json") < text.index("import _logging")
    assert "from typing import Any" not in text


def test_subcommand_imports():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets3.yaml"))
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.subcommand_imports(tree)
    for name in ["pets", "owners"]:
        line = f"from cli_package.{name} import app as {name}"
        assert line in text

    # check the references are added, too
    assert "from other.foo.bar import stype as other_command" in text
    assert "from sna import app as child" in text


def test_app_definition():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets3.yaml"))
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.app_definition(tree)
    assert 'app = typer.Typer(no_args_is_help=True, help="Pet management application")' in text
    tree.hidden_op = True
    hidden_text = uut.app_definition(tree)
    assert 'app = typer.Typer(no_args_is_help=True, hidden=True, help="Pet management application")' in hidden_text
    for name, command in {
        "pets_": "pet",
        "owners_": "owners",
        "other_command_": "other-command",
        "child_": "child",
    }.items():
        # NOTE: this is not universal, but works here
        line = f'app.add_typer({name}, name="{command}")'
        assert line in text

    tree.hidden_op = True
    hidden_text = uut.app_definition(tree)
    assert 'app = typer.Typer(no_args_is_help=True, hidden=True, help="Pet management application")' in hidden_text


def _op(command: str, identifier: str, **kwargs: Any) -> LayoutNode:
    return LayoutNode(command=command, identifier=identifier, **kwargs)


def _group(command: str, identifier: str, children: list[LayoutNode], **kwargs: Any) -> LayoutNode:
    return LayoutNode(command=command, identifier=identifier, children=children, **kwargs)


def test_app_definition_hides_parents_without_visible_operations():
    def spec_op(op_id: str, **extra: Any) -> dict[str, Any]:
        return {OP_ID: op_id, RESPONSES: {"200": {DESC: "ok"}}, **extra}

    oas = {
        PATHS: {
            "/visible": {"get": spec_op("visibleOp")},
            "/gone": {"delete": spec_op("goneOp", deprecated=True)},
            "/old": {"delete": spec_op("oldOp", **{X_DEPRECATED: "1.2.3"})},
            "/blank": {"get": spec_op("blankOp", **{X_DEPRECATED: ""})},
        }
    }
    visible = _op("show", "visibleOp")
    gone = _op("remove", "goneOp")
    old = _op("old", "oldOp")
    root = LayoutNode(
        command="main",
        identifier="main",
        description="Root",
        children=[
            _group("visible", "visible_group", [visible]),
            _group("deprecated", "deprecated_group", [gone, old]),
            _group("mixed", "mixed_group", [gone, visible]),
            _group("nested-visible", "nested_visible", [
                _group("inner", "nested_visible_inner", [
                    _group("deep", "nested_visible_deep", [visible]),
                ]),
                gone,
            ]),
            _group("nested-hidden", "nested_hidden", [
                _group("inner", "nested_hidden_inner", [
                    _group("deep", "nested_hidden_deep", [old]),
                ]),
                gone,
            ]),
            _group("with-ref", "with_ref", [
                gone,
                LayoutNode(
                    command="extra",
                    identifier="extra",
                    reference=ReferenceSubcommand(package="other.pkg"),
                ),
            ]),
            _group("ref-nested", "ref_nested", [
                _group("inner", "ref_nested_inner", [
                    LayoutNode(
                        command="extra",
                        identifier="nested_extra",
                        reference=ReferenceSubcommand(package="other.pkg", app_name="stype"),
                    ),
                ]),
                old,
            ]),
            _group("ignored", "ignored_group", [
                _op("show", "visibleOp", ignore=True),
                gone,
            ]),
            _group("bugged", "bugged_group", [
                _group("inner", "bugged_inner", [visible], bugs=["bug-1"]),
                gone,
            ]),
            _group("blank-x", "blank_x", [_op("blank", "blankOp")]),
        ],
    )
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.app_definition(root)

    mounted = [
        'app.add_typer(visible_group_, name="visible")',
        'app.add_typer(deprecated_group_, name="deprecated")',
        'app.add_typer(mixed_group_, name="mixed")',
        'app.add_typer(nested_visible_, name="nested-visible")',
        'app.add_typer(nested_hidden_, name="nested-hidden")',
        'app.add_typer(with_ref_, name="with-ref")',
        'app.add_typer(ref_nested_, name="ref-nested")',
        'app.add_typer(ignored_group_, name="ignored")',
        'app.add_typer(bugged_group_, name="bugged")',
        'app.add_typer(blank_x_, name="blank-x")',
    ]
    for line in mounted:
        assert line in text
    assert "hidden=True" not in text

    hidden_typer = 'app = typer.Typer(no_args_is_help=True, hidden=True, help="")'
    shown_typer = 'app = typer.Typer(no_args_is_help=True, help="")'
    for command in ("deprecated", "nested-hidden", "ignored", "bugged"):
        assert hidden_typer in uut.app_definition(root.find(command))
    for command in ("visible", "mixed", "nested-visible", "with-ref", "ref-nested", "blank-x"):
        assert shown_typer in uut.app_definition(root.find(command))

    visible_text = uut.app_definition(root.find("nested-visible"))
    assert 'app.add_typer(nested_visible_inner_, name="inner")' in visible_text
    assert "hidden=True" not in visible_text
    deep_visible = uut.app_definition(root.find("nested-visible", "inner"))
    assert 'app.add_typer(nested_visible_deep_, name="deep")' in deep_visible
    assert shown_typer in uut.app_definition(root.find("nested-visible", "inner", "deep"))

    hidden_text = uut.app_definition(root.find("nested-hidden"))
    assert 'app.add_typer(nested_hidden_inner_, name="inner")' in hidden_text
    assert hidden_typer in hidden_text
    assert hidden_typer in uut.app_definition(root.find("nested-hidden", "inner"))
    deep_hidden = uut.app_definition(root.find("nested-hidden", "inner"))
    assert 'app.add_typer(nested_hidden_deep_, name="deep")' in deep_hidden
    assert hidden_typer in uut.app_definition(root.find("nested-hidden", "inner", "deep"))

    ref_text = uut.app_definition(root.find("ref-nested"))
    assert 'app.add_typer(ref_nested_inner_, name="inner")' in ref_text
    assert "hidden=True" not in ref_text


def test_app_definition_hides_hidden_op_commands():
    oas = {
        PATHS: {
            "/visible": {
                "get": {
                    OP_ID: "visibleOp",
                    RESPONSES: {"200": {DESC: "ok"}},
                }
            }
        }
    }
    visible = _op("show", "visibleOp")
    secret = _op("secret", "visibleOp", hidden_op=True)
    root = LayoutNode(
        command="main",
        identifier="main",
        description="Root",
        children=[
            _group("flagged-ops", "flagged_ops", [secret]),
            _group("mixed-flag", "mixed_flag", [secret, visible]),
            _group("flagged-group", "flagged_group", [visible], hidden_op=True),
            _group("nested-flag", "nested_flag", [
                _group("inner", "nested_flag_inner", [visible], hidden_op=True),
            ]),
            _group("hidden-ref", "hidden_ref", [
                secret,
                LayoutNode(
                    command="extra",
                    identifier="extra",
                    reference=ReferenceSubcommand(package="other.pkg"),
                    hidden_op=True,
                ),
            ]),
        ],
    )
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.app_definition(root)
    assert 'app.add_typer(flagged_ops_, name="flagged-ops")' in text
    assert 'app.add_typer(mixed_flag_, name="mixed-flag")' in text
    assert 'app.add_typer(flagged_group_, name="flagged-group")' in text
    assert 'app.add_typer(nested_flag_, name="nested-flag")' in text
    assert 'app.add_typer(hidden_ref_, name="hidden-ref")' in text
    assert "hidden=True" not in text

    hidden_typer = 'app = typer.Typer(no_args_is_help=True, hidden=True, help="")'
    shown_typer = 'app = typer.Typer(no_args_is_help=True, help="")'
    assert hidden_typer in uut.app_definition(root.find("flagged-ops"))
    assert shown_typer in uut.app_definition(root.find("mixed-flag"))
    assert hidden_typer in uut.app_definition(root.find("flagged-group"))
    assert hidden_typer in uut.app_definition(root.find("nested-flag"))
    assert hidden_typer in uut.app_definition(root.find("hidden-ref"))

    nested_text = uut.app_definition(root.find("nested-flag"))
    assert 'app.add_typer(nested_flag_inner_, name="inner")' in nested_text
    assert hidden_typer in uut.app_definition(root.find("nested-flag", "inner"))

    ref_text = uut.app_definition(root.find("hidden-ref"))
    assert 'app.add_typer(extra_, name="extra")' in ref_text


def test_op_path_arguments():
    oas = open_oas(asset_filename("misc3.yaml"))
    operations = map_operations(oas.get(PATHS))
    op = operations.get("testPathParams")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    path_params = uut.op_params(op, "path")

    lines = uut.op_path_arguments(path_params)
    text = "\n".join(lines)

    assert 'num_feet: Annotated[int | None, typer.Option(show_default=False, help="Number of feet")] = None' in text
    assert (
        'species: Annotated[str | None, typer.Option(help="Species name in Latin without spaces")] = "monkey"'
        in text
    )
    assert (
        'neutered: Annotated[bool | None, typer.Option("--neutered/--no-neutered", hidden=True, help="Ouch")] = True'
        in text
    )
    assert (
        'birthday: Annotated[datetime | None, typer.Option(show_default=False, help="When is the party?")] = None'
        in text
    )
    assert 'must_have: Annotated[str, typer.Argument(show_default=False)]' in text
    assert 'your_boat: Annotated[float, typer.Option(help="Pi is always good")] = 3.14159' in text
    assert 'foobar: Annotated[Any | None, typer.Option(show_default=False, hidden=True)] = None' in text

    # make sure we ignore the query params
    assert 'situation: Annotated' not in text
    assert 'more: Annotated' not in text

    # retest with some hard-coded parameters
    lines = uut.op_path_arguments(path_params, {"mustHave": None, "species": "frog"})
    text = "\n".join(lines)
    assert "species: Annotated" not in text
    assert "mustHave: Annotated" not in text


def test_op_query_arguments():
    oas = open_oas(asset_filename("misc3.yaml"))
    operations = map_operations(oas.get(PATHS))
    op = operations.get("testPathParams")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    query_params = uut.op_params(op, "query")
    properties = uut.params_to_settable_properties(query_params)

    lines = uut.op_query_arguments(properties)
    text = "\n".join(lines)

    assert (
        'situation: Annotated[str, typer.Option(help="Query param at path level, likely unused")] = "anything goes"'
        in text
    )
    assert (
        'limit: Annotated[int | None, typer.Option(min=1, max=100, '
        'show_default=False, help="How many items to return at one time (max 100)")] = None'
        in text
    )
    assert (
        'another_qparam: Annotated[str | None, typer.Option(show_default=False, help="Query parameter")] = None'
        in text
    )
    assert 'more: Annotated[bool | None, typer.Option("--more/--no-more", hidden=True)] = False' in text
    assert (
        'day_value: Annotated[DayValue | None, '
        'typer.Option(show_default=False, case_sensitive=False, hidden=True)] = None'
        in text
    )
    assert (
        'page_size: Annotated[int | None, typer.Option(help="Maximum items per page")] = 100'
        in text
    )
    assert (
        'str_list_prop: Annotated[list[str] | None, typer.Option(show_default=False)] = None'
        in text
    )
    assert (
        'enum_with_default: Annotated[EnumWithDefault | None, typer.Option(case_sensitive=False)] = "TheOtherThing"'
        in text
    )
    assert (
        'str_enum_with_int_values: Annotated[StrEnumWithIntValues | None, typer.Option(case_sensitive=False)] = "1"'
        in text
    )
    assert (
        'type_: Annotated[int | None, typer.Option("--type", show_default=False)] = None'
        in text
    )
    assert (
        'param_with_enum_ref: Annotated[ParamWithEnumRef | None, typer.Option(case_sensitive=False, '
        'help="Species type")] = "frog"'
        in text
    )
    assert (
        'addr_street: Annotated[str | None, typer.Option(show_default=False, '
        'help="Street address (e.g. 123 Main Street, POBox 507)")] = None'
        in text
    )
    assert (
        'addr_city: Annotated[str | None, typer.Option(show_default=False)] = None'
        in text
    )
    assert (
        'addr_state: Annotated[str | None, typer.Option(show_default=False)] = None'
        in text
    )
    assert (
        'addr_zip_code: Annotated[str | None, typer.Option(show_default=False)] = None'
        in text
    )
    assert (
        'favorite_day: Annotated[FavoriteDay | None, typer.Option(show_default=False, '
        'case_sensitive=True)] = None'
        in text
    )
    assert (
        'crazy_enum: Annotated[CrazyEnum | None, typer.Option(case_sensitive=False)] = "1.0"'
        in text
    )
    assert (
        'list_enum_def_list: Annotated[list[ListEnumDefList] | None, typer.Option(case_sensitive=False)] '
        '= ["1", "8"]'
        in text
    )
    assert (
        'list_int_enum: Annotated[list[ListIntEnum] | None, typer.Option(case_sensitive=False)] = [7]'
        in text
    )

    # make sure path params not included
    assert 'num_feet: Annotated' not in text
    assert 'must_have: Annotated' not in text

    # retest with some hardcoded params
    lines = uut.op_query_arguments(properties, {"favoriteDay": "1776-07-04", "addr.city": "San Fran"})
    text = "\n".join(lines)
    assert "favorite_day: Annotated" not in text
    assert "addr_city: Annotated" not in text


def test_op_body_arguments():
    oas = open_oas(asset_filename("misc3.yaml"))
    operations = map_operations(oas.get(PATHS))
    op = operations.get("testPathParams")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    body_params = uut.op_body_settable_properties(op)

    lines = uut.op_body_arguments(body_params)
    text = "\n".join(lines)
    assert 'name: Annotated[str | None, typer.Option(show_default=False, help="Pet name")] = None' in text
    assert 'tag: Annotated[str | None, typer.Option(show_default=False, help="Pet classification")] = None' in text
    assert (
        'another_value: Annotated[str | None, typer.Option(hidden=True, '
        'help="A string with a default")] = "Anything goes"'
        in text
    )
    assert (
        'flavor: Annotated[Species | None, '
        'typer.Option(show_default=False, case_sensitive=False, help="Species type")] = None'
        in text
    )
    assert (
        'bin_string: Annotated[BinString | None, typer.Option(case_sensitive=False)] = "4"'
        in text
    )
    assert(
        'optional_list: Annotated[list[str] | None, typer.Option(show_default=False)] = None'
        in text
    )
    assert(
        'first_choice: Annotated[list[str] | None, typer.Option(show_default=False)] = None'
        in text
    )
    assert (
        'list_various: Annotated[list[int] | None, typer.Option(show_default=False)] = None'
        in text
    )
    assert (
        'format_: Annotated[str | None, typer.Option("--format")] = "text"'
        in text
    )
    assert (
        'gone: Annotated[str | None, typer.Option(show_default=False, hidden=True, '
        'help="To be removed")] = None'
        in text
    )
    assert (
        'best_day: Annotated[DayOfWeek | None, typer.Option(show_default=False, '
        'case_sensitive=True, help="enum buried in all-of")] = None'
        in text
    )
    assert (
        'inconsistent: Annotated[Inconsistent | None, typer.Option(case_sensitive=False)] = "2"'
        in text
    )
    assert (
        'non_list_def: Annotated[list[NonListDef] | None, typer.Option(case_sensitive=False)] = ["1.1"]'
        in text
    )

    # this is filtered out bu the op_body_settable_properties
    assert 'bogus: Annodated' not in text

    # make sure read-only not included
    assert 'id: Annotated' not in text

    # retest with some hardcoded params
    lines = uut.op_body_arguments(body_params, {"format": 1, "optionalList": None})
    text = "\n".join(lines)
    assert "format_: Annotated" not in text
    assert "optional_list: Annotated" not in text


@pytest.mark.parametrize(
    ["names", "expected"],
    [
        pytest.param(None, "", id="None"),
        pytest.param(PaginationNames(), "", id="empty"),
        pytest.param(
            PaginationNames(page_size="fooBar"),
            f'page_info = _r.PageParams({S2}max_count=_max_count,{S2}page_size_name="fooBar",'
            f'{S2}page_size_value=foo_bar,{S1})',
            id="page_size",
        ),
        pytest.param(
            PaginationNames(page_start="snaFoo"),
            f'page_info = _r.PageParams({S2}max_count=_max_count,{S2}page_start_name="snaFoo",'
            f'{S2}page_start_value=sna_foo,{S1})',
            id="page_start",
        ),
        pytest.param(
            PaginationNames(item_start="eastWest"),
            f'page_info = _r.PageParams({S2}max_count=_max_count,{S2}item_start_name="eastWest",'
            f'{S2}item_start_value=east_west,{S1})',
            id="item_start",
        ),
        pytest.param(
            PaginationNames(items_property="northSouth"),
            f'page_info = _r.PageParams({S2}items_property_name="northSouth",{S1})',
            id="items_property",
        ),
        pytest.param(
            PaginationNames(next_header="upDown"),
            f'page_info = _r.PageParams({S2}max_count=_max_count,{S2}next_header_name="upDown",{S1})',
            id="next_header",
        ),
        pytest.param(
            PaginationNames(next_property="leftRight"),
            f'page_info = _r.PageParams({S2}max_count=_max_count,{S2}next_property_name="leftRight",{S1})',
            id="next_property",
        ),
    ]
)
def test_pagination_creation(names, expected) -> None:
    node = LayoutNode(command="foo", identifier="bar", pagination=names)
    uut = CliGenerator(package_name="foo", oas={})
    result = uut.pagination_creation(node)
    assert expected == result.strip()


@pytest.mark.parametrize(
    ["hardcoded", "expected"],
    [
        pytest.param({"node": 1}, 'node = 1', id="number"),
        pytest.param({"fooBar": "snaFoo"}, 'foo_bar = "snaFoo"', id="camel"),
        pytest.param({"foo": True}, 'foo = True', id="True"),
        pytest.param({"foo": False}, 'foo = False', id="False"),
        pytest.param({"sna": None}, 'sna = None', id="None"),
        pytest.param({"node": []}, 'node = []', id="list-empty"),
        pytest.param({"node": ['value1', 'item2']}, 'node = ["value1", "item2"]', id="list-str"),
    ],
)
def test_hardcoded(hardcoded: dict[str, Any], expected: str) -> None:
    uut = CliGenerator(package_name="foo", oas={})
    text = uut.initialize_hardcoded(hardcoded)
    assert "# initialize hard-coded values" in text
    assert expected in text


@pytest.mark.parametrize(
    ["command", "has_details"],
    [
        pytest.param(LayoutNode(command="foo", identifier="foo"), False, id="no-summary"),
        pytest.param(LayoutNode(command="foo", identifier="foo", summary_fields=["abc"]), True, id="summary"),
    ],
)
def test_op_infra_arguments(command, has_details):
    oas = open_oas(asset_filename("misc3.yaml"))
    uut = CliGenerator(package_name="cli_package", oas=oas)

    lines = uut.command_infra_arguments(command, False)
    text = "\n".join(lines)

    # check standard arguments
    assert "_api_host: _a.ApiHostOption" in text
    assert "_api_key: _a.ApiKeyOption" in text
    assert "_api_timeout: _a.ApiTimeoutOption" in text
    assert "_log_level: _a.LogLevelOption" in text
    assert "_out_fmt: _a.OutputFormatOption" in text
    assert "_out_style: _a.OutputStyleOption" in text
    details_option = '_details: _a.DetailsOption'
    if has_details:
        assert details_option in text
    else:
        assert details_option not in text
    assert "_raw_body: _a.RawBodyOption" not in text

    # the host default comes from the generated constants module
    assert '= _c.DEFAULT_HOST' in text
    assert uut.default_host == "http://petstore.swagger.io/v1"


def test_op_infra_arguments_operation_server():
    common = "https://api.workforce.mangoapps.com/api/v1"
    other = "https://widgets.example/api"
    oas = {
        SERVERS: [{URL: common}],
        PATHS: {
            "/businesses/by_email": {
                "post": {
                    OP_ID: "postBusinessesByEmail",
                    SERVERS: [{URL: common}, {URL: "https://dev.example/api/v1"}],
                },
            },
            "/widgets": {
                "get": {
                    OP_ID: "listWidgets",
                    SERVERS: [{URL: other}],
                },
            },
        },
    }
    uut = CliGenerator(package_name="cli_package", oas=oas)

    same = uut.command_infra_arguments(LayoutNode(command="create", identifier="postBusinessesByEmail"), True)
    assert "_api_host: _a.ApiHostOption = _c.DEFAULT_HOST" in same
    assert "_raw_body: _a.RawBodyOption = None" in same

    different = uut.command_infra_arguments(LayoutNode(command="list", identifier="listWidgets"), True)
    assert f'_api_host: _a.ApiHostOption = "{other}"' in different
    assert "_raw_body: _a.RawBodyOption = None" in different


def test_op_check_missing():
    oas = open_oas(asset_filename("misc3.yaml"))
    operations = map_operations(oas.get(PATHS))
    op = operations.get("testPathParams")
    uut = CliGenerator(package_name="cli_package", oas=oas, raw_body=False)
    query_params = uut.op_params(op, "query")
    body_params = uut.op_body_settable_properties(op)

    text = uut.op_check_missing(query_params, body_params)

    # infra
    assert 'if _api_key is None:' in text
    assert 'missing.append("--api-key")' in text

    # query parameters
    assert 'if another_qparam is None:' in text
    assert 'missing.append("--another-qparam")' in text
    assert 'if more is None' not in text  # only required

    # body params
    assert 'missing.append("--name")' in text
    assert 'missing.append("--id")' not in text  # not read-only
    assert 'missing.append("--tag")' not in text  # only required
    assert "_raw_body" not in text


def test_op_check_missing_raw_body():
    oas = open_oas(asset_filename("misc3.yaml"))
    operations = map_operations(oas.get(PATHS))
    op = operations.get("testPathParams")
    uut = CliGenerator(package_name="cli_package", oas=oas, raw_body=True)
    query_params = uut.op_params(op, "query")
    body_params = uut.op_body_settable_properties(op)

    text = uut.op_check_missing(query_params, body_params)

    # query parameters stay required even when a raw body is provided
    assert "if another_qparam is None:" in text
    assert text.index("if another_qparam is None:") < text.index("if _raw_body is None:")

    # required body parameters are checked only when --raw-body is omitted
    assert "if _raw_body is None:" in text
    assert "if name is None and _raw_body is None:" not in text
    assert text.index("if _raw_body is None:") < text.index("if name is None:")
    assert 'missing.append("--name")' in text
    assert 'missing.append("--id")' not in text  # not read-only
    assert 'missing.append("--tag")' not in text  # only required


def test_summary_display():
    uut = CliGenerator(package_name="foo", oas={})

    command = LayoutNode(command="foo", identifier="foo", summary_fields=["abc", "defGhi"])
    text = uut.summary_display(command)
    assert 'if not _details:' in text
    assert 'data = _d.allowed(data, ["abc", "defGhi"])' in text

    command = LayoutNode(command="foo", identifier="foo")
    text = uut.summary_display(command)
    assert '' == text

def test_hidden():
    uut = CliGenerator(package_name="foo", oas={})

    command = LayoutNode(command="foo", identifier="foo", hidden_fields=["xYz", "@bc"])
    text = uut.hidden(command)
    assert 'data = _d.remove(data, ["xYz", "@bc"])' in text

    command = LayoutNode(command="foo", identifier="foo")
    text = uut.hidden(command)
    assert '' == text

def test_allowed():
    uut = CliGenerator(package_name="foo", oas={})

    command = LayoutNode(command="foo", identifier="foo", allowed_fields=["sN@", "bAr"])
    text = uut.allowed(command)
    assert 'data = _d.allowed(data, ["sN@", "bAr"])' in text

    command = LayoutNode(command="foo", identifier="foo")
    text = uut.allowed(command)
    assert '' == text

def test_function_definition_no_arg_help():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets.yaml"))
    show = tree.find("show")
    listed = tree.find("list")

    enabled = CliGenerator(package_name="cli_package", oas=oas)
    show_text = enabled.function_definition(show)
    assert '@app.command("show", no_args_is_help=True, short_help="Info for a specific pet")' in show_text
    list_text = enabled.function_definition(listed)
    assert '@app.command("list", short_help="List all pets")' in list_text
    assert "no_args_is_help" not in list_text.split("def ", 1)[0]

    disabled = CliGenerator(package_name="cli_package", oas=oas, no_arg_help=False)
    text = disabled.function_definition(show)
    assert '@app.command("show", short_help="Info for a specific pet")' in text
    assert "no_args_is_help" not in text


def test_function_definition_without_short_help():
    oas = {
        PATHS: {
            "/widgets/{widgetId}": {
                "get": {OP_ID: "showWidget"},
            },
        },
    }
    item = LayoutNode(command="show", identifier="showWidget")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)
    assert '@app.command("show")\n' in text
    assert "short_help" not in text
    assert "no_args_is_help" not in text


def test_function_definition_item():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets2.yaml"))
    item = tree.find("pet", "create")
    uut = CliGenerator(package_name="cli_package", oas=oas, raw_body=False)
    text = uut.function_definition(item)
    assert '@app.command("create", short_help="Create a pet")' in text
    assert 'def create_pets(' in text
    assert '# handler for createPets: POST /pets' in text

    # check standard arguments
    assert "_api_host: _a.ApiHostOption" in text
    assert "_api_key: _a.ApiKeyOption" in text
    assert "_api_timeout: _a.ApiTimeoutOption" in text
    assert "_log_level: _a.LogLevelOption" in text
    assert "_out_fmt: _a.OutputFormatOption" in text
    assert "_out_style: _a.OutputStyleOption" in text
    assert "_details: _a.DetailsOption" in text

    # check the body of the function
    assert "_l.init_logging(_log_level)" in text
    assert 'headers = _r.request_headers(_api_key, content_type="application/json")' in text
    assert 'url = _r.create_url(_api_host, "pets")' in text
    assert 'columns = ["east", "south", "north"]' in text
    assert 'params = {}' in text
    assert 'data = _r.request("POST", url, headers=headers, params=params, body=body, timeout=_api_timeout)' in text
    assert 'data = _d.remove(data, ["sna", "foo", "bar"])' in text
    assert 'data = _d.allowed(data, ["red-sox", "bruins"])' in text
    assert 'display(data, _out_fmt, _out_style, columns=columns)' in text
    assert '_e.handle_exceptions(ex)' in text
    assert 'data = _d.allowed(data, ["name"])' in text

    # make sure the missing parameter checks are present
    assert 'missing.append("--api-key")' in text
    assert 'missing.append("--name")' in text
    assert ' _e.handle_exceptions(_e.MissingRequiredError(missing))' in text
    assert "_raw_body" not in text
    assert "decode_json" not in text


def test_function_definition_raw_body():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets2.yaml"))
    item = tree.find("pet", "create")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert "if _raw_body is None:" in text
    assert "        if name is None:" in text
    assert "        if id is None:" in text
    assert "if name is None and _raw_body is None:" not in text
    assert 'missing.append("--api-key")' in text
    assert "if _api_key is None and _raw_body is None:" not in text

    formed = (
        "if _raw_body is not None:\n"
        "        body = _j.decode_json(_raw_body)\n"
        "    else:\n"
        "        body = {}"
    )
    assert formed in text
    assert text.index(formed) < text.index('body["name"] = name') < text.index("try:")


def test_module_uses_raw_body():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets.yaml"))
    create = tree.find("add")
    listed = tree.find("list")

    plain = CliGenerator(package_name="cli_package", oas=oas, raw_body=False)
    assert not plain.module_uses_raw_body([])
    assert not plain.module_uses_raw_body([create])

    raw = CliGenerator(package_name="cli_package", oas=oas)
    assert raw.module_uses_raw_body([create])
    assert not raw.module_uses_raw_body([listed])
    assert not raw.module_uses_raw_body([])


def test_function_definition_raw_body_without_body():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets.yaml"))
    item = tree.find("list")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert "_raw_body" not in text
    assert "decode_json" not in text
    assert "body=body" not in text


def test_function_definition_forced_single():
    oas = open_oas(asset_filename("misc3.yaml"))
    item = LayoutNode(command="create", identifier="snaFooCreate")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)
    assert '@app.command("create", short_help="Create a normally messed up situation")' in text
    assert 'def sna_foo_create(' in text
    assert '# handler for snaFooCreate: POST /sna/foo' in text

    # check standard arguments
    assert "_api_host: _a.ApiHostOption" in text
    assert "_api_key: _a.ApiKeyOption" in text
    assert "_api_timeout: _a.ApiTimeoutOption" in text
    assert "_log_level: _a.LogLevelOption" in text
    assert "_out_fmt: _a.OutputFormatOption" in text
    assert "_out_style: _a.OutputStyleOption" in text

    # check a couple of the args
    assert 'attachments_id: Annotated[str | None, typer.Option(show_default=False)] = None,' in text
    assert (
        'attachments_edge_color: Annotated[Color | None, typer.Option(show_default=False, case_sensitive=False)] = None'
        in text
    )

    # no summary field, so no details flag
    assert "_details: _a.DetailsOption" not in text

    # body is a complex list that gets simplified to a single item, but added to body as list
    assert 'body = {}' in text
    assert 'attachments = {}' in text
    assert 'attachments["id"] = attachments_id' in text
    assert 'attachments["edgeColor"] = attachments_edge_color' in text
    assert 'body["attachments"] = [attachments]  # convert to list' in text
    assert 'body = [body]  # convert to list' not in text

    # check the body of the function
    assert "_l.init_logging(_log_level)" in text
    assert 'headers = _r.request_headers(_api_key, content_type="application/json")' in text
    assert 'url = _r.create_url(_api_host, "sna/foo")' in text
    assert 'params = {}' in text
    assert 'data = _r.request("POST", url, headers=headers, params=params, body=body, timeout=_api_timeout)' in text
    assert 'display(data, _out_fmt, _out_style)' in text
    assert '_e.handle_exceptions(ex)' in text

    # make sure the missing parameter checks are present
    assert 'missing.append("--api-key")' in text
    assert ' _e.handle_exceptions(_e.MissingRequiredError(missing))' in text

    # more testing with hardcoded parameters
    item.hardcoded = {
        "attachments.id": "deadbeef",
        "attachments.edgeColor": "green",
    }
    text = uut.function_definition(item)
    assert 'attachments_id: Annotated[' not in text
    assert 'attachments_edge_color: Annotated[' not in text
    assert '# initialize hard-coded values' in text
    assert 'attachments_id = "deadbeef"' in text
    assert 'attachments_edge_color = "green"' in text


def test_function_definition_repeated_parents() -> None:
    oas = open_oas(asset_filename("cyclic_body.yaml"))
    oas[PATHS]["/pets"] = {
        "get": {OP_ID: "listPets", SUM: "List pets"},
    }
    subscribe = LayoutNode(command="subscribe", identifier="createSubscription")
    listed = LayoutNode(command="list", identifier="listPets")
    root = LayoutNode(
        command="main",
        identifier="main",
        description="Main",
        children=[subscribe, listed],
    )
    uut = CliGenerator(package_name="cli_package", oas=oas)

    text = uut.function_definition(subscribe)
    assert 'def create_subscription(' in text
    assert "profile1 = {}" in text
    assert "data1 = {}" in text
    assert 'profile1["name"] = data_attributes_profile_name' in text
    assert 'profile1["data"] = data1' in text
    assert 'body["profile"] = profile' in text
    assert [] == uut.errors

    operations = uut.tree_data(root)["operations"]
    assert ["subscribe", "list"] == [item["name"] for item in operations]
    listed_text = uut.function_definition(listed)
    assert 'def list_pets(' in listed_text


def test_function_definition_paged():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets.yaml"))
    item = tree.find("list")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert '@app.command("list", short_help="List all pets")' in text
    assert 'def list_pets(' in text

    # check arguments
    assert (
        'limit: Annotated[int | None, typer.Option(max=100, show_default=False, '
        'help="How many items to return at one time (max 100)")]'
        in text
    )
    assert '_api_host: _a.ApiHostOption' in text
    assert '_log_level: _a.LogLevelOption' in text
    assert '_max_count: _a.MaxCountOption' in text

    # double check a few important body differences
    assert (
        f'page_info = _r.PageParams({S2}max_count=_max_count,{S2}page_size_name="limit",{S2}page_size_value=limit,{S1})'
        in text
    )
    assert 'data = _r.depaginate(page_info, url, headers=headers, params=params, timeout=_api_timeout)' in text


def test_function_hidden_op():
    oas = open_oas(asset_filename("pet2.yaml"))
    tree = file_to_tree(asset_filename("layout_pets.yaml"))
    item = tree.find("list")
    item.hidden_op = True
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert '@app.command("list", hidden=True, short_help="List all pets")' in text
    assert 'def list_pets(' in text
    assert "_l.get_logger().warning" not in text


def test_function_deprecated():
    oas = open_oas(asset_filename("misc3.yaml"))
    item = LayoutNode(command='sna', identifier='snafooCheck')
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert '@app.command("sna", hidden=True, short_help="Check on how messed up things are")' in text
    assert 'def snafoo_check(' in text

    # check a couple arguments
    assert '_api_host: _a.ApiHostOption' in text
    assert '_log_level: _a.LogLevelOption' in text

    # check the warning log
    assert '_l.get_logger().warning("snafooCheck is deprecated and should not be used.")' in text

    uut.hide_deprecated = False
    visible = uut.function_definition(item)
    assert '@app.command("sna", short_help="Check on how messed up things are")' in visible
    assert "hidden=True" not in visible
    assert '_l.get_logger().warning("snafooCheck is deprecated and should not be used.")' in visible


def test_function_x_deprecated():
    oas = open_oas(asset_filename("misc3.yaml"))
    item = LayoutNode(command='sna', identifier='snafooDelete')
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert '@app.command("sna", hidden=True, short_help="Straighten things out")' in text
    assert 'def snafoo_delete(' in text

    # check a couple arguments
    assert '_api_host: _a.ApiHostOption' in text
    assert '_log_level: _a.LogLevelOption' in text

    # check the warning log
    assert '_l.get_logger().warning("snafooDelete was deprecated in 3.2.1, and should not be used.")' in text


def test_function_header_params():
    oas = open_oas(asset_filename("misc3.yaml"))
    item = LayoutNode(command='sna', identifier='testPathParams')
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    # check that the header enums are defined -- no need to check all the fields of each enum
    assert 'class Color(str, Enum):' in text

    # check function argument (aka CLI option)
    assert (
        'has_param: Annotated[int | None, typer.Option(show_default=False, help="Parameter in header")] = None'
        in text
    )
    assert (
        'color: Annotated[Color | None, typer.Option(show_default=False, case_sensitive=False)] = None'
        in text
    )

    # make sure we add to headers
    assert 'user_headers = {}' in text
    assert 'if has_param is None:' in text
    assert 'user_headers["hasParam"] = has_param' in text
    assert (
        'headers = _r.request_headers(_api_key, content_type="application/json", **user_headers)'
        in text
    )

    # make sure the missing parameter checks are present
    assert 'if has_param is None:' in text
    assert 'missing.append("--has-param")' in text
    assert ' _e.handle_exceptions(_e.MissingRequiredError(missing))' in text

    # test with a hardcoded header parameter
    item.hardcoded["hasParam"] = 23
    text = uut.function_definition(item)
    assert "has_param: Annotated" not in text  # no more function parameter
    assert "# initialize hard-coded values" in text
    assert "has_param = 23" in text  # initialization
    assert "if has_param is None" in text  # still checks missing


def test_function_definition_missing_path_parameter() -> None:
    oas = open_oas(asset_filename("pets_missing.yaml"))
    item = LayoutNode(command="migrate-pet", identifier="migratePet")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert "pet_id" in text
    assert ["Missing path parameter for migratePet: petId"] == uut.errors

    immediate = CliGenerator(
        package_name="cli_package",
        oas=oas,
        error_handling=ErrorHandling.IMMEDIATE,
    )
    with pytest.raises(CodeGeneration, match="Missing path parameter for migratePet: petId"):
        immediate.function_definition(item)


def test_function_definition_unknown_type() -> None:
    oas = open_oas(asset_filename("pets_unknown.yaml"))
    item = LayoutNode(command="show-pet", identifier="showPet")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert "pet_id: Annotated[Any, typer.Argument(show_default=False)]" in text
    assert ["Unknown parameter type for showPet: pet_id"] == uut.errors
    assert "from typing import Any" not in uut.standard_imports(operations=True)

    immediate = CliGenerator(
        package_name="cli_package",
        oas=oas,
        error_handling=ErrorHandling.IMMEDIATE,
    )
    with pytest.raises(CodeGeneration, match="Unknown parameter type for showPet: pet_id"):
        immediate.function_definition(item)


def test_cli_object_parameter_is_unknown() -> None:
    uut = CliGenerator(package_name="cli_package", oas={})
    assert uut.is_unknown_parameter_type("Any")
    assert uut.is_unknown_parameter_type("Any | None")
    assert uut.is_unknown_parameter_type("dict[str, Any]")
    assert uut.is_unknown_parameter_type("list[dict[str, Any]]")
    assert not uut.is_unknown_parameter_type("str")
    assert not uut.is_unknown_parameter_type("list[str]")
    assert not uut.is_unknown_parameter_type("Anything")
    assert not uut.is_unknown_parameter_type("Company")

    uut.check_unknown_types(
        "getRecent",
        [
            'properties: Annotated[dict[str, Any] | None, typer.Option(show_default=False)] = None',
            "_api_key: _a.ApiKeyOption = None",
        ],
    )
    assert ["Unknown parameter type for getRecent: properties"] == uut.errors


UNKNOWN_MESSAGE = "Unknown parameter type for showPet: pet_id"
KNOWN_ARG = "pet_id: Annotated[str, typer.Argument(show_default=False)]"
UNKNOWN_ARG = "pet_id: Annotated[Any, typer.Argument(show_default=False)]"


def test_annotated_pytype() -> None:
    uut = CliGenerator(package_name="cli_package", oas={})
    assert "str" == uut.annotated_pytype(KNOWN_ARG)
    assert "Any" == uut.annotated_pytype(UNKNOWN_ARG)
    assert "dict[str, Any] | None" == uut.annotated_pytype(
        'properties: Annotated[dict[str, Any] | None, typer.Option(show_default=False)] = None'
    )
    assert uut.annotated_pytype("_api_key: _a.ApiKeyOption = None") is None
    assert uut.annotated_pytype("pet_id: Annotated[str]") is None
    assert uut.annotated_pytype("pet_id: Annotated[list[str]") is None
    assert uut.annotated_pytype("pet_id: Annotated[str,]") is None


def test_check_unknown_types(caplog: pytest.LogCaptureFixture) -> None:
    uut = CliGenerator(package_name="cli_package", oas={}, error_handling=ErrorHandling.IGNORE)
    with caplog.at_level("ERROR"):
        uut.check_unknown_types("showPet", [KNOWN_ARG, "_api_key: _a.ApiKeyOption = None"])
    assert [] == [record.message for record in caplog.records]
    assert [] == uut.errors

    caplog.clear()
    with caplog.at_level("ERROR"):
        uut.check_unknown_types("showPet", [UNKNOWN_ARG])
        assert [UNKNOWN_MESSAGE] == [record.message for record in caplog.records]
        assert [] == uut.errors

    uut.error_handling = ErrorHandling.DEFER
    caplog.clear()
    with caplog.at_level("ERROR"):
        uut.check_unknown_types("showPet", [UNKNOWN_ARG])
        assert [UNKNOWN_MESSAGE] == [record.message for record in caplog.records]
        assert [UNKNOWN_MESSAGE] == uut.errors

    uut.error_handling = ErrorHandling.IMMEDIATE
    uut.errors.clear()
    caplog.clear()
    with (
        caplog.at_level("ERROR"),
        pytest.raises(CodeGeneration, match=UNKNOWN_MESSAGE)
    ):
        uut.check_unknown_types("showPet", [UNKNOWN_ARG])
        assert [UNKNOWN_MESSAGE] == [record.message for record in caplog.records]


def test_function_definition_path_level_parameter() -> None:
    oas = open_oas(asset_filename("pets_missing.yaml"))
    item = LayoutNode(command="show-pet", identifier="showPet")
    uut = CliGenerator(package_name="cli_package", oas=oas)
    text = uut.function_definition(item)

    assert "pet_id: Annotated[str, typer.Argument(show_default=False)]" in text
    assert [] == uut.errors


def test_check_unknown_types_reports_body_and_collections() -> None:
    uut = CliGenerator(package_name="cli_package", oas={}, error_handling=ErrorHandling.DEFER)
    uut.check_unknown_types(
        "updatePet",
        [
            'payload: Annotated[Any | None, typer.Option(show_default=False)] = None',
            'name: Annotated[str | None, typer.Option(show_default=False)] = None',
        ],
    )
    assert ["Unknown parameter type for updatePet: payload"] == uut.errors

    uut.errors.clear()
    uut.check_unknown_types(
        "listPets",
        ['tags: Annotated[list[Any] | None, typer.Option(show_default=False)] = None'],
    )
    assert ["Unknown parameter type for listPets: tags"] == uut.errors

    uut.errors.clear()
    uut.check_unknown_types(
        "showPet",
        ['kind: Annotated[Anything | None, typer.Option(show_default=False)] = None'],
    )
    assert [] == uut.errors


def test_main():
    uut = CliGenerator(package_name="cli_package", oas={})
    text = uut.main()
    assert 'if __name__ == "__main__":' in text
    assert "app()" in text


@pytest.mark.parametrize(
    ["oas_filename", "layout_filename", "expected"],
    [
        pytest.param(
            "pet2.yaml",
            "layout_pets.yaml",
            {
                'description': 'Manage pets',
                'name': 'main',
                'operations': [
                    {
                        'function': 'create_pets',
                        'help': 'Create a pet',
                        'method': 'POST',
                        'name': 'add',
                        'operationId': 'createPets',
                        'path': '/pets'
                    },
                    {
                        'function': 'delete_pet_by_id',
                        'help': 'Delete a pet',
                        'method': 'DELETE',
                        'name': 'delete',
                        'operationId': 'deletePetById',
                        'path': '/pets/{petId}'
                    },
                    {
                        'function': 'list_pets',
                        'help': 'List all pets',
                        'method': 'GET',
                        'name': 'list',
                        'operationId': 'listPets',
                        'path': '/pets'
                    },
                    {
                        'function': 'show_pet_by_id',
                        'help': 'Info for a specific pet',
                        'method': 'GET',
                        'name': 'show',
                        'operationId': 'showPetById',
                        'path': '/pets/{petId}'
                    }
                ]
            },
            id="single",
        ),
        pytest.param(
            "pet2.yaml",
            "layout_pets2.yaml",
            {
                'description': 'Pet management application',
                 'name': 'main',
                 'operations': [
                    {'name': 'owners', 'subcommandId': 'owners'},
                    {'name': 'pet', 'subcommandId': 'pets'},
                    {'name': 'vets', 'subcommandId': 'veterinarians'},
                ]
            },
            id="subcommands",
        )
    ]
)
def test_tree_data(oas_filename, layout_filename, expected):
    oas = open_oas(asset_filename(oas_filename))
    uut = CliGenerator(package_name="cli", oas=oas)
    node = file_to_tree(asset_filename(layout_filename))

    result = uut.tree_data(node)
    assert expected == result


@pytest.mark.parametrize(
    ["oas_filename", "layout_filename", "tree_filename"],
    [
        pytest.param("pet2.yaml", "layout_pets.yaml", "tree_pets.yaml", id="simple"),
        pytest.param("ct.yaml", "layout_cloudtruth.yaml", "tree_cloudtruth.yaml", id="nested"),
    ]
)
def test_tree_yaml(oas_filename, layout_filename, tree_filename):
    oas = open_oas(asset_filename(oas_filename))
    uut = CliGenerator(package_name="cli", oas=oas)
    node = file_to_tree(asset_filename(layout_filename))
    expected = Path(asset_filename(tree_filename)).read_text()
    assert expected == uut.get_tree_yaml(node)


def test_tree_function():
    node = LayoutNode(command="bar", identifier="foo_bar")
    uut = CliGenerator(package_name="cli", oas={})

    text = uut.tree_function(node)
    assert '@app.command("commands", short_help="Display commands tree for bar sub-commands")' in text
    assert 'def show_commands' in text
    assert '"""Show bar sub-commands.' in text
    assert 'display_opt: _a.TreeDisplayOption = _a.TreeDisplay.HELP' in text
    assert 'depth: _a.MaxDepthOption = 5' in text
    assert 'search: _a.TreeSearchOption = None' in text
    assert '_t.tree(path.as_posix(), "foo_bar", display_opt, depth, search)' in text


def test_copy_json_files_only_when_raw_body():
    oas = open_oas(asset_filename("pet2.yaml"))
    plain = CliGenerator(package_name="cli", oas=oas, raw_body=False)
    raw = CliGenerator(package_name="cli", oas=oas)

    assert "_json.py" not in plain.default_infra_files().values()
    assert "test_json.py" not in plain.default_test_files().values()
    assert "_json.py" in raw.default_infra_files().values()
    assert "test_json.py" in raw.default_test_files().values()

    with TemporaryDirectory() as temp_dir:
        directory = Path(temp_dir)
        plain.copy_infrastructure_files(temp_dir)
        plain.copy_test_files(temp_dir)
        names = {path.name for path in directory.iterdir()}
        assert "_json.py" not in names
        assert "test_json.py" not in names

        raw.copy_infrastructure_files(temp_dir)
        raw.copy_test_files(temp_dir)
        names = {path.name for path in directory.iterdir()}
        assert "_json.py" in names
        assert "test_json.py" in names
        assert "decode_json" in (directory / "_json.py").read_text()
        assert "decode_json" in (directory / "test_json.py").read_text()


def test_env_vars():
    pytest.param("pet2.yaml", "layout_pets.yaml", "tree_pets.yaml", id="simple"),
    oas = open_oas(asset_filename("pet2.yaml"))
    node = file_to_tree(asset_filename("layout_pets.yaml"))

    default_host = "random-url"
    default_timeout = 10
    default_log_level = "debug"
    env_host = ["MY_HOST", "SERVICE_URL", "API_URL"]
    env_key = ["MY_KEY", "API_TOKEN"]
    env_log_level = ["LEVEL"]
    env_timeout = "TIMEOUT"

    uut = CliGenerator(
        package_name="pets",
        oas=oas,
        env_host=env_host,
        env_key=env_key,
        env_log_level=env_log_level,
        env_timeout=env_timeout,
        default_host=default_host,
        default_timeout=default_timeout,
        default_log_level=default_log_level,
    )

    with TemporaryDirectory() as temp_dir:
        directory = Path(temp_dir)

        # create the files
        uut.copy_infrastructure_files(temp_dir)
        uut.generate_files(node, temp_dir)

        # check argument environment variable names are updated
        content = (directory / "_arguments.py").read_text()
        assert 'ENV_API_HOST = ["MY_HOST", "SERVICE_URL", "API_URL"]' in content
        assert 'ENV_API_KEY = ["MY_KEY", "API_TOKEN"]' in content
        assert 'ENV_API_TIME = "TIMEOUT"' in content
        assert 'ENV_LOG_LEVEL = "LEVEL"' in content

        content = (directory / "_constants.py").read_text()
        assert 'DEFAULT_HOST = "random-url"' in content

        # check default values are updated
        content = (directory / "main.py").read_text()
        assert "from pets import _constants as _c" in content
        assert '_api_host: _a.ApiHostOption = _c.DEFAULT_HOST' in content
        assert '_api_timeout: _a.ApiTimeoutOption = 10' in content
        assert '_log_level: _a.LogLevelOption = _a.LogLevel.DEBUG' in content
