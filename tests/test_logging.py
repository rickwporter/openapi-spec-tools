from openapi_spec_tools.constants import LOG_CLASS
from openapi_spec_tools.logging import get_logger


def test_get_logger() -> None:
    log = get_logger("openapi_spec_tools.utils")
    assert log.name == f"{LOG_CLASS}.utils"

    nested = get_logger("openapi_spec_tools.cli.utils")
    assert nested.name == f"{LOG_CLASS}.cli.utils"
