from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from openapi_spec_tools.api_gen.config import ApiConfig
from openapi_spec_tools.api_gen.types import BodyType


def test_api_config_defaults():
    uut = ApiConfig()

    assert uut.package_name is None
    assert uut.error_handling is None
    assert uut.body_type is None
    assert not hasattr(uut, "raw_body")
    assert not hasattr(uut, "no_arg_help")
    assert not hasattr(uut, "hide_deprecated")


def test_api_config_from_yaml():
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "generator.yaml"
        path.write_text("package_name: pets\nbody_type: opaque\n", encoding="utf-8")
        config = ApiConfig.from_yaml(path)

    assert ApiConfig(package_name="pets", body_type=BodyType.OPAQUE) == config


def test_api_config_rejects_invalid_body_type():
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "generator.yaml"
        path.write_text("package_name: pets\nbody_type: nested\n", encoding="utf-8")
        with pytest.raises(ValueError, match="body_type"):
            ApiConfig.from_yaml(path)


def test_api_config_rejects_cli_properties():
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "generator.yaml"
        path.write_text("package_name: pets\nraw_body: false\n", encoding="utf-8")
        with pytest.raises(ValueError, match="raw_body"):
            ApiConfig.from_yaml(path)

        config = ApiConfig.from_yaml(path, strict=False)

    assert ApiConfig(package_name="pets") == config
