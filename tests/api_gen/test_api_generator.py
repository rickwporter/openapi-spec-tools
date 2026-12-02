import pytest

from openapi_spec_tools.core.utils import map_operations
from openapi_spec_tools.core.utils import open_oas
from openapi_spec_tools.layout.types import LayoutNode
from tests.api_gen.helpers import TestApiGenerator
from tests.constants import DESC
from tests.constants import ENUM
from tests.constants import OP_ID
from tests.constants import PATHS
from tests.constants import REQUIRED
from tests.constants import SERVERS
from tests.constants import SUM
from tests.constants import URL
from tests.constants import X_REF
from tests.helpers import asset_filename


@pytest.mark.parametrize(
    ["prop", "max_len", "expected"],
    [
        pytest.param({}, 10, "", id="empty"),
        pytest.param({SUM: "Short summary. With sentence."}, 50, "  # Short summary. With sentence.", id="sum-sent"),
        pytest.param({DESC: "Short desc. With sentence."}, 50, "  # Short desc. With sentence.", id="desc-sent"),
        pytest.param({DESC: "Description", SUM: "Summary"}, 50, "  # Summary", id="both"),
        pytest.param({SUM: "Short summary. With sentence."}, 25, "  # Short summary...", id="sentence"),
        pytest.param({SUM: "Short summary. With sentence."}, 10, "  # Short summ...", id="truncated"),
        pytest.param({REQUIRED: True, SUM: "some help"}, 100, "  # some help [required]", id="required"),
        pytest.param({REQUIRED: True, SUM: "Requires some help"}, 100, "  # Requires some help", id="req-desc"),
        pytest.param({REQUIRED: True, SUM: "End with space "}, 100, "  # End with space [required]", id="req-space"),
        pytest.param({REQUIRED: True}, 100, "  # [required]", id="req-only"),
        pytest.param({REQUIRED: True, X_REF: "RefName"}, 100, "  # see RefName for info [required]", id="req-ref"),
        pytest.param({ENUM: ["a", "t", 0]}, 100, "  # choices: a, t, 0", id="enum"),
        pytest.param({X_REF: "ShortReferenceName"}, 100, "  # see ShortReferenceName for info", id="ref"),
    ]
)
def test_property_help(prop, max_len, expected):
    uut = TestApiGenerator(package_name="", oas={}, max_help_length=max_len)
    assert expected == uut.property_help(prop)


def test_standard_imports():
    uut = TestApiGenerator(package_name="api_package", oas={})
    text = uut.standard_imports()
    assert 'from typing import Any' in text
    assert 'from datetime import datetime' in text
    assert 'from api_package import _constants as _c' in text
    assert 'from api_package import _environment as _e' in text

@pytest.mark.parametrize(
    ["args", "default_host", "expected"],
    [
        pytest.param(
            {},
            None,
            """\
_api_host: str | None = None,  # API host, read from API_HOST if not provided
_api_key: str | None = None,  # API key for bearer auth, read from API_KEY if not provided
_api_timeout: int | None = None,  # timeout for operation, read from API_TIMEOUT if not provided, defaults to 5
_log_level: str | None = None,  # log level, read from API_LOG_LEVEL if not provided, defaults to info\
""",
            id="defaults",
        ),
        pytest.param(
            {
                "env_host": "MY_HOST",
                "env_key": "YOUR_KEY",
                "env_timeout": "THEIR_TIME",
                "default_timeout": 30,
                "env_log_level": "SOME_LOG_LEVEL",
                "default_log_level": "blah",
            },
            "localhost",
            """\
_api_host: str | None = None,  # API host, read from MY_HOST if not provided, defaults to localhost
_api_key: str | None = None,  # API key for bearer auth, read from YOUR_KEY if not provided
_api_timeout: int | None = None,  # timeout for operation, read from THEIR_TIME if not provided, defaults to 30
_log_level: str | None = None,  # log level, read from SOME_LOG_LEVEL if not provided, defaults to blah\
""",
            id="updates",
        )
    ]
)
def test_command_infra_arguments(
    args, default_host,
    expected,
):
    uut = TestApiGenerator(package_name="api_package", oas={}, **args)
    uut.default_host = default_host
    node = LayoutNode(command="foo", identifier="bar")
    args = uut.command_infra_arguments(node)
    text = "\n".join(args)
    assert expected == text


def test_operation_server_host_default():
    common = "https://api.workforce.mangoapps.com/api/v1"
    other = "https://widgets.example/api"
    oas = {
        SERVERS: [{URL: common}],
        PATHS: {
            "/businesses/by_email": {
                "post": {
                    OP_ID: "postBusinessesByEmail",
                    SERVERS: [{URL: common}],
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
    uut = TestApiGenerator(package_name="api_package", oas=oas)
    by_email = uut.operations["postBusinessesByEmail"]
    widgets = uut.operations["listWidgets"]

    same = uut.init_infra_args(by_email)
    assert 'default=_c.DEFAULT_HOST, except_missing=True' in same

    different = uut.init_infra_args(widgets)
    assert f'default="{other}", except_missing=True' in different

    help_text = "\n".join(
        uut.command_infra_arguments(LayoutNode(command="list", identifier="listWidgets"))
    )
    assert f"defaults to {other}" in help_text


def test_op_path_arguments():
    oas = open_oas(asset_filename("misc3.yaml"))
    operations = map_operations(oas.get(PATHS))
    op = operations.get("testPathParams")
    uut = TestApiGenerator(package_name="api_package", oas=oas)
    path_params = uut.op_params(op, "path")

    args = uut.op_path_arguments(path_params)
    text = "\n".join(args)

    assert 'num_feet: int | None = None,  # Number of feet' in text
    assert 'species: str | None = "monkey",  # Species name in Latin without spaces' in text
    assert 'neutered: bool | None = True,  # Ouch' in text
    assert 'birthday: datetime | None = None,  # When is the party?' in text
    assert 'must_have: str,' in text
    assert 'your_boat: float = 3.14159,  # Pi is always good' in text
    assert 'foobar: Any | None = None,' in text

    # make sure we ignore the query params
    assert 'situation: ' not in text
    assert 'more: ' not in text


def test_op_query_arguments():
    oas = open_oas(asset_filename("misc3.yaml"))
    operations = map_operations(oas.get(PATHS))
    op = operations.get("testPathParams")
    uut = TestApiGenerator(package_name="api_package", oas=oas)
    query_params = uut.op_params(op, "query")
    properties = uut.params_to_settable_properties(query_params)

    args = uut.op_query_arguments(properties)
    text = "\n".join(args)

    assert 'situation: str = "anything goes",  # Query param at path level, likely unused' in text
    assert 'limit: int | None = None,  # How many items to return at one time (max 100)' in text
    assert 'another_qparam: str | None = None,  # Query parameter' in text
    assert 'more: bool | None = False,' in text
    assert 'day_value: DayValue | None = None,' in text
    assert 'page_size: int | None = 100,  # Maximum items per page' in text
    assert 'str_list_prop: list[str] | None = None,' in text
    assert 'enum_with_default: EnumWithDefault | None = "TheOtherThing",' in text
    assert 'str_enum_with_int_values: StrEnumWithIntValues | None = "1",' in text
    assert 'type_: int | None = None,' in text
    assert 'param_with_enum_ref: ParamWithEnumRef | None = "frog",  # Species type' in text
    assert 'addr_street: str | None = None,  # Street address (e.g. 123 Main Street, POBox 507)' in text
    assert 'addr_city: str | None = None,' in text
    assert 'addr_state: str | None = None,' in text
    assert 'addr_zip_code: str | None = None,' in text
    assert 'favorite_day: FavoriteDay | None = None,' in text
    assert 'crazy_enum: CrazyEnum | None = "1.0",' in text
    assert 'list_enum_def_list: list[ListEnumDefList] | None = ["1", "8"],' in text
    assert 'list_int_enum: list[ListIntEnum] | None = [7],' in text

    # make sure path params not included
    assert 'num_feet: Annotated' not in text
    assert 'must_have: Annotated' not in text
