from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from openapi_spec_tools.cli_gen.config import CliConfig


def test_cli_config_defaults():
    uut = CliConfig()

    assert uut.package_name is None
    assert uut.raw_body is None
    assert uut.no_arg_help is None
    assert uut.hide_deprecated is None


def test_cli_config_overrides():
    uut = CliConfig(
        package_name="pets",
        raw_body=True,
        no_arg_help=False,
        hide_deprecated=True,
    )

    assert "pets" == uut.package_name
    assert uut.raw_body
    assert uut.no_arg_help is False
    assert uut.hide_deprecated


def test_cli_config_from_yaml():
    text = """\
package_name: pets
raw_body: False
no_arg_help: False
hide_deprecated: False
"""
    expected = CliConfig(
        package_name="pets",
        raw_body=False,
        no_arg_help=False,
        hide_deprecated=False,
    )
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "generator.yaml"
        path.write_text(text, encoding="utf-8")
        assert expected == CliConfig.from_yaml(path)


def test_cli_config_from_yaml_extra_properties():
    with TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "generator.yaml"
        path.write_text("package_name: pets\nnot_a_field: 1\n", encoding="utf-8")
        with pytest.raises(ValueError, match="not_a_field"):
            CliConfig.from_yaml(path)
