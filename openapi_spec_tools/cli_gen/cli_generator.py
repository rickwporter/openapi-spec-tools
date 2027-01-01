"""Declares the Generator class that is used for most of the CLi generation capability."""
import os
import re
from pathlib import Path
from typing import Any

import yaml

from openapi_spec_tools.base_gen import COLLECTIONS
from openapi_spec_tools.base_gen import NL
from openapi_spec_tools.base_gen import SEP1
from openapi_spec_tools.base_gen import SEP2
from openapi_spec_tools.base_gen import BaseGenerator
from openapi_spec_tools.base_gen import is_case_sensitive
from openapi_spec_tools.base_gen import maybe_quoted
from openapi_spec_tools.base_gen import quoted
from openapi_spec_tools.base_gen import simple_escape
from openapi_spec_tools.base_gen import to_snake_case
from openapi_spec_tools.cli_gen._tree import TreeField
from openapi_spec_tools.cli_gen.config import CliConfig
from openapi_spec_tools.core import OasField
from openapi_spec_tools.core import _or
from openapi_spec_tools.core import get_logger
from openapi_spec_tools.core import operation_is_deprecated
from openapi_spec_tools.layout import LayoutNode

logger = get_logger(__name__)

# Generated CLI args look like: name: Annotated[<type>, typer.Option(...)].
# Nested commas in types such as dict[str, Any] stay inside the captured type.
_ANNOTATED_PYTYPE = re.compile(r"Annotated\[(.+?),\s*typer\.")
_STANDALONE_ANY = re.compile(r"\bAny\b")


class CliGenerator(BaseGenerator):
    """Provides the majority of the CLI generation functions.

    Store a few key things to avoid the need for passing them all around, but most of the "action"
    is driven by an outside actor. This was done in an object-oriented fashion so pieces can be
    overridden by consumers.
    """

    def __init__(
        self,
        *args,
        config: CliConfig | None = None,
        raw_body: bool | None = None,
        no_arg_help: bool | None = None,
        hide_deprecated: bool | None = None,
        **kwargs,
    ):
        """Initialize CLI generation options on top of the shared generator settings.

        Default values are as follows:
        * raw_body - True
        * no_arg_help - True
        * hide_deprecated - True
        """
        super().__init__(*args, config=config, **kwargs)
        cli_config = config or CliConfig()
        self.raw_body = _or(raw_body, cli_config.raw_body, True)
        self.no_arg_help = _or(no_arg_help, cli_config.no_arg_help, True)
        self.hide_deprecated = _or(hide_deprecated, cli_config.hide_deprecated, True)

    def default_infra_files(self) -> dict[Path, str]:
        """Default infrastructure files to be copied."""
        base_gen =  Path(__file__).parent.parent / "base_gen"
        cli_gen = Path(__file__).parent
        files = {
            **super().default_infra_files(),
            base_gen / "_logging.py": "_logging.py",
            base_gen / "_requests.py": "_requests.py",
            cli_gen / "_arguments.py": "_arguments.py",
            cli_gen / "_display.py": "_display.py",
            cli_gen / "_exceptions.py": "_exceptions.py",
            cli_gen / "_tree.py": "_tree.py",
        }
        if self.raw_body:
            files[cli_gen / "_json.py"] = "_json.py"
        return files

    def default_infra_replacements(self) -> dict[str, str]:
        """Default infrastructure line replacements."""
        return {
            **super().default_infra_replacements(),
            "openapi_spec_tools.base_gen": self.package_name,
            __package__: self.package_name,
            # NOTE: these will only really impact _arguments.py -- use same mechanism for simplicity
            'ENV_API_HOST = "API_HOST"': f'ENV_API_HOST = {maybe_quoted(self.env_host)}',
            'ENV_API_KEY = "API_KEY"': f'ENV_API_KEY = {maybe_quoted(self.env_key)}',
            'ENV_API_TIME = "API_TIMEOUT"': f'ENV_API_TIME = {maybe_quoted(self.env_timeout)}',
            'ENV_LOG_LEVEL = "LOG_LEVEL"': f'ENV_LOG_LEVEL = {maybe_quoted(self.env_log_level)}',
        }

    def default_test_files(self) -> dict[Path, str]:
        """Default test files to be copied."""
        test_gen = Path(__file__).parent.parent.parent / "tests"
        base_test = test_gen / "base_gen"
        cli_test = test_gen / "cli_gen"
        files = {
            base_test / "test_logging.py": "test_logging.py",
            base_test / "test_requests.py": "test_requests.py",
            cli_test / "__init__.py": "__init__.py",
            cli_test / "test_display.py": "test_display.py",
            cli_test / "test_exceptions.py": "test_exceptions.py",
            cli_test / "test_main.py": "test_main.py",
            cli_test / "test_tree.py": "test_tree.py",
        }
        if self.raw_body:
            files[cli_test / "test_json.py"] = "test_json.py"
        return files

    def default_test_replacements(self) -> dict[str, str]:
        """Default test file line replacements."""
        test_package = "tests"
        return {
            "tests.cli_gen": test_package,
            "tests.base_gen": test_package,
            "tests.assets.arg_test": f"{self.package_name}.main",
            "openapi_spec_tools.base_gen": self.package_name,
            "openapi_spec_tools.cli_gen": self.package_name,
            __package__: self.package_name,
        }

    def standard_imports(self, operations: bool, include_json: bool = False) -> str:
        """Get the standard imports for all CLI modules."""
        # standard packages
        text = """
from datetime import date  # noqa: F401
from datetime import datetime  # noqa: F401
from enum import Enum  # noqa: F401
from pathlib import Path
"""
        if operations:
            text += "from typing import Annotated  # noqa: F401" + NL

        # third party
        text += NL + "import typer" + NL
        if operations:
            text += "from rich_objects import display" + NL

        # local
        text += f"\nfrom {self.package_name} import _arguments as _a\n"
        if operations:
            text += f"from {self.package_name} import _constants as _c\n"
        text += f"from {self.package_name} import _display as _d  # noqa: F401\n"
        if operations:
            text += f"from {self.package_name} import _exceptions as _e\n"
            if include_json:
                text += f"from {self.package_name} import _json as _j\n"
            text += f"""\
from {self.package_name} import _logging as _l
from {self.package_name} import _requests as _r
"""
        text += f"from {self.package_name} import _tree as _t" + NL
        return text

    def subcommand_imports(self, node: LayoutNode) -> str:
        """Get the imports needed for the subcommands/children."""
        imports = [
            f"from {self.package_name}.{to_snake_case(n.identifier)} import app as {to_snake_case(n.identifier)}_"
            for n in node.subcommands()
        ]
        for n in node.references():
            var_name = self.variable_name(n.command)
            imports.append(f"from {n.reference.package} import {n.reference.app_name} as {var_name}_")

        if not imports:
            return ""

        # NOTE: use sorted to avoid issue if user has used unsorted sub-commands
        return NL.join(sorted(imports)) + NL

    def command_hidden(self, node: LayoutNode) -> bool:
        """Return whether the generated command for ``node`` is hidden.

        ``hidden_op`` hides the command. When ``hide_deprecated`` is true, a deprecated
        operation is also hidden. A parent is hidden when every generated child command is hidden.
        """
        if node.hidden_op or node.skip_generation():
            return True

        if not node.children:
            op_data = self.operations.get(node.identifier) or {}
            return self.hide_deprecated and operation_is_deprecated(op_data)

        for child in node.children:
            if not self.command_hidden(child):
                return False

        return True


    def app_definition(self, node: LayoutNode) -> str:
        """Get the main typer application/start point, and "overhead" of dealing with children.

        A parent command is hidden when ``hidden_op`` is set, or when every child
        command is hidden.
        """
        hidden = ", hidden=True" if self.command_hidden(node) else ""
        result = f"""
app = typer.Typer(no_args_is_help=True{hidden}, help="{simple_escape(node.description)}")
"""
        for child in node.subcommands():
            result += f"""\
app.add_typer({to_snake_case(child.identifier)}_, name="{child.command}")
"""
        for child in node.references():
            result += f"""\
app.add_typer({self.variable_name(child.command)}_, name="{child.command}")
"""
        result += "\n"

        return result

    def main(self) -> str:
        """Get the text for the main function in the CLI file."""
        return """

if __name__ == "__main__":
    app()
"""

    def command_infra_arguments(self, command: LayoutNode, raw_body: bool) -> list[str]:
        """Get the standard CLI function arguments to the command."""
        operation = self.operations.get(command.identifier) if command.identifier else None
        args = [
            f'_api_host: _a.ApiHostOption = {self.api_host_default(operation)}',
            '_api_key: _a.ApiKeyOption = None',
            f'_api_timeout: _a.ApiTimeoutOption = {self.default_timeout}',
            f'_log_level: _a.LogLevelOption = _a.LogLevel.{self.default_log.upper()}',
            '_out_fmt: _a.OutputFormatOption = _a.OutputFormat.TABLE',
            '_out_style: _a.OutputStyleOption = _a.OutputStyle.ALL',
        ]
        if command.summary_fields:
            args.append('_details: _a.DetailsOption = False')
        if command.pagination and command.pagination.sizeable():
            args.append('_max_count: _a.MaxCountOption = None')
        if raw_body:
            args.append('_raw_body: _a.RawBodyOption = None')
        return args

    def annotated_pytype(self, argument: str) -> str | None:
        """Return the type from an ``Annotated[...]`` CLI argument line.

        Lines that do not match ``Annotated[<type>, typer.`` are ignored.
        """
        match = _ANNOTATED_PYTYPE.search(argument)
        if not match:
            return None
        return match.group(1).strip()

    def is_unknown_parameter_type(self, py_type: str) -> bool:
        """Return whether a CLI parameter type uses standalone ``Any``.

        Typer cannot handle ``Any`` or object types such as ``dict[str, Any]``.
        """
        return bool(_STANDALONE_ANY.search(py_type))

    def check_unknown_types(self, op_id: str, arguments: list[str]) -> None:
        """Record CLI arguments whose Python type cannot be determined.

        Every mode logs the error. Ignore then continues. Immediate raises
        CodeGeneration. Defer stores the message for the caller to report.
        """
        unknown = []
        for line in arguments:
            py_type = self.annotated_pytype(line)
            if py_type is None:
                continue
            if self.is_unknown_parameter_type(py_type):
                unknown.append(line.split(":", 1)[0].strip())

        names = sorted(set(unknown))
        if not names:
            return

        message = f"Unknown parameter type for {op_id}: {', '.join(names)}"
        self.add_error(message)

    def include_raw_body(self, body_params: dict[str, Any]) -> bool:
        """Return whether this command accepts an unchecked JSON body."""
        if not self.raw_body:
            return False
        return bool(body_params)

    def module_uses_raw_body(self, operations: list[LayoutNode]) -> bool:
        """Return whether any command in this module accepts an unchecked JSON body."""
        for command in operations:
            op = self.operations.get(command.identifier)
            if self.include_raw_body(self.op_body_settable_properties(op)):
                return True
        return False

    def op_body_formation(self, body_params: dict[str, Any]) -> str:
        """Create the request body, or decode ``--raw-body`` when that flag is set."""
        formed = super().op_body_formation(body_params)
        if not formed or not self.include_raw_body(body_params):
            return formed

        indented = "\n".join(f"    {line}" if line else line for line in formed.split("\n"))
        return (
            f"{SEP1}if _raw_body is not None:"
            f"{SEP2}body = _j.decode_json(_raw_body)"
            f"{SEP1}else:"
            f"{indented}"
        )

    def property_to_argument(self, prop: dict[str, Any], allow_required: bool) -> str:
        """Convert a property into a typer argument."""
        prop_name = prop.get(OasField.NAME)
        var_name = self.variable_name(prop_name)
        description = prop.get(OasField.DESCRIPTION) or ""
        required = prop.get(OasField.REQUIRED, False)
        deprected = prop.get(OasField.DEPRECATED, False)
        x_deprecated = prop.get(OasField.X_DEPRECATED, None)
        schema_default = prop.get(OasField.DEFAULT)
        collection = COLLECTIONS.get(prop.get(OasField.X_COLLECT))
        enum_values = prop.get(OasField.ENUM)
        py_type = self.get_parameter_pytype(prop)
        if not py_type:
            # Typer cannot handle Any, so keep the fallback without importing it.
            py_type = 'Any'

        typer_args = []
        if py_type in ("int", "float"):
            schema_min = prop.get(OasField.MIN)
            if schema_min is not None:
                typer_args.append(f"min={schema_min}")
            schema_max = prop.get(OasField.MAX)
            if schema_max is not None:
                typer_args.append(f"max={schema_max}")
        if collection:
            py_type = f"{collection}[{py_type}]"
        if allow_required and required and schema_default is None:
            typer_type = 'typer.Argument'
            typer_args.append('show_default=False')
            arg_default = ""
        else:
            typer_type = 'typer.Option'
            if py_type == "bool":
                option = self.option_name(prop_name)
                no_option = option.replace("--", "--no-", 1)
                typer_args.insert(0, quoted(f"{option}/{no_option}"))
            elif prop_name.lower() in self.reserved:
                # when the variable name is changed to avoid conflict with builtins, add an option with "original" name
                typer_args.insert(0, quoted(self.option_name(prop_name)))
            if not required:
                py_type = f"{py_type} | None"
            if schema_default is None:
                arg_default = " = None"
                typer_args.append('show_default=False')
                # RUF013 - cannot have typer.Option() defaulting to a type (None) outside the declared type
                if required and "None" not in py_type:
                    py_type += " | None"
            elif collection and not isinstance(schema_default, list):
                arg_default = f" = [{maybe_quoted(schema_default)}]"
            else:
                arg_default = f" = {maybe_quoted(schema_default)}"
        if enum_values:
            case_sensitive = is_case_sensitive(enum_values)
            typer_args.append(f"case_sensitive={case_sensitive}")
        if deprected or x_deprecated:
            typer_args.append("hidden=True")
        if description:
            typer_args.append(f'help="{simple_escape(description)}"')
        comma = ', '

        typer_decl = f"{typer_type}({comma.join(typer_args)}"
        return f'{var_name}: Annotated[{py_type}, {typer_decl})]{arg_default}'

    def op_path_arguments(
        self,
        path_params: list[dict[str, Any]],
        hardcoded: dict[str, Any] | None = None,
    ) -> list[str]:
        """Convert all path parameters into typer arguments."""
        args = []
        for param in path_params:
            if hardcoded and param.get(OasField.NAME) in hardcoded:
                continue
            arg = self.property_to_argument(param, allow_required=True)
            args.append(arg)

        return args

    def op_query_arguments(
        self,
        query_params: list[dict[str, Any]],
        hardcoded: dict[str, Any] | None = None,
    ) -> list[str]:
        """Convert query parameters to typer arguments."""
        args = []
        for param in query_params:
            if hardcoded and param.get(OasField.NAME) in hardcoded:
                continue
            arg = self.property_to_argument(param, allow_required=False)
            args.append(arg)

        return args

    def op_body_arguments(
        self,
        body_params: dict[str, Any],
        hardcoded: dict[str, Any] | None = None,
    ) -> list[str]:
        """Convert the body parameters dictionary into a list of CLI function arguments."""
        args = []
        for prop_name, prop_data in body_params.items():
            if hardcoded and prop_name in hardcoded:
                continue
            prop_data[OasField.NAME.value] = prop_name
            arg = self.property_to_argument(prop_data, allow_required=False)
            args.append(arg)

        return args

    def op_check_missing(self, query_params: list[dict[str, Any]], body_params: dict[str, Any]) -> str:
        """Check for missing required parameters."""
        lines = ["[]"]
        lines.append("if _api_key is None:")
        lines.append('    missing.append("--api-key")')

        for param in query_params:
            if param.get(OasField.REQUIRED, False):
                var_name = self.variable_name(param.get(OasField.NAME))
                option = self.option_name(var_name)
                lines.append(f'if {var_name} is None:')
                lines.append(f'    missing.append("{option}")')

        body_lines = []
        for prop_name, prop_data in body_params.items():
            if prop_data.get(OasField.REQUIRED):
                var_name = self.variable_name(prop_name)
                option = self.option_name(prop_name)
                body_lines.append(f'if {var_name} is None:')
                body_lines.append(f'    missing.append("{option}")')

        if body_lines and self.include_raw_body(body_params):
            lines.append("if _raw_body is None:")
            lines.extend(f"    {line}" for line in body_lines)
        else:
            lines.extend(body_lines)

        return SEP1.join(lines)

    def summary_display(self, node: LayoutNode) -> str:
        """Add the call to summarize the return value when there are summary fields."""
        if not node.summary_fields:
            return ""

        lines = ["if not _details:"]
        args = [quoted(v) for v in node.summary_fields]
        lines.append(f"    data = _d.allowed(data, [{', '.join(args)}])")
        return SEP2 + SEP2.join(lines)

    def hidden(self, node: LayoutNode) -> str:
        """Add the call to remove the hidden fields."""
        if not node.hidden_fields:
            return ""

        args = [quoted(v) for v in node.hidden_fields]
        return f"{SEP2}data = _d.remove(data, [{', '.join(args)}])"

    def allowed(self, node: LayoutNode) -> str:
        """Add the call to only pass allowed fields."""
        if not node.allowed_fields:
            return ""

        args = [quoted(v) for v in node.allowed_fields]
        return f"{SEP2}data = _d.allowed(data, [{', '.join(args)}])"


    def columns(self, node: LayoutNode) -> str:
        """Add column formation variable."""
        if not node.display_columns:
            return ""

        args = [quoted(v) for v in node.display_columns]
        return f"{SEP1}columns = [{', '.join(args)}]"

    def initialize_hardcoded(
        self,
        hardcoded: dict[str, Any],
    ) -> str:
        """Initialize any hard-coded variables in the function."""
        if not hardcoded:
            return ""

        lines = ["# initialize hard-coded values"]
        for name, value in hardcoded.items():
            lines.append(f"{self.variable_name(name)} = {maybe_quoted(value)}")
        return NL + SEP1 + SEP1.join(lines)

    def pagination_creation(self, command: LayoutNode) -> str:
        """Create the 'page_info' variable."""
        if not command.pagination:
            return ''
        args = {}
        names = command.pagination
        if names.sizeable():
            args["max_count"] = "_max_count"
        if names.page_size:
            args["page_size_name"] = quoted(names.page_size)
            args["page_size_value"] = self.variable_name(names.page_size)
        if names.page_start:
            args["page_start_name"] = quoted(names.page_start)
            args["page_start_value"] = self.variable_name(names.page_start)
        if names.item_start:
            args["item_start_name"] = quoted(names.item_start)
            args["item_start_value"] = self.variable_name(names.item_start)
        if names.items_property:
            args["items_property_name"] = quoted(names.items_property)
        if names.next_header:
            args["next_header_name"] = quoted(names.next_header)
        if names.next_property:
            args["next_property_name"] = quoted(names.next_property)

        if not args:
            return ''

        arg_text = ','.join([f"{SEP2}{k}={v}" for k, v in args.items()])
        return f"{SEP1}page_info = _r.PageParams({arg_text},{SEP1})"

    def function_definition(self, node: LayoutNode) -> str:
        """Generate the function text for the provided LayoutNode."""
        op = self.operations.get(node.identifier)
        method = op.get(OasField.X_METHOD).upper()
        path = op.get(OasField.X_PATH)
        path_params = self.op_params(op, "path")
        query_params = self.params_to_settable_properties(self.op_params(op, "query"))
        header_params = self.params_to_settable_properties(self.op_params(op, "header"))
        body_params = self.op_body_settable_properties(op)
        command_args = [quoted(node.command)]
        columns = self.columns(node)

        req_args = []
        if node.pagination:
            req_func = "depaginate"
            req_args.append("page_info")
        else:
            req_func = "request"
            req_args.append(quoted(method))
        req_args.extend([
            "url",
            "headers=headers",
            "params=params",
        ])
        if body_params:
            req_args.append("body=body")
        req_args.append("timeout=_api_timeout")

        deprecation_warning = ""
        deprecated = op.get(OasField.DEPRECATED, False)
        x_deprecated = op.get(OasField.X_DEPRECATED, None)
        is_hidden = False
        if x_deprecated:
            is_hidden = self.hide_deprecated
            message = f"{node.identifier} was deprecated in {x_deprecated}, and should not be used."
            deprecation_warning = SEP1 + f'_l.get_logger().warning("{message}")'
        elif deprecated:
            is_hidden = self.hide_deprecated
            message = f"{node.identifier} is deprecated and should not be used."
            deprecation_warning = SEP1 + f'_l.get_logger().warning("{message}")'
        if node.hidden_op or is_hidden:
            command_args.append("hidden=True")

        func_name = self.function_name(node.identifier)
        func_args = []
        func_args.extend(self.op_path_arguments(path_params, node.hardcoded))
        func_args.extend(self.op_query_arguments(query_params, node.hardcoded))
        func_args.extend(self.op_query_arguments(header_params, node.hardcoded))
        func_args.extend(self.op_body_arguments(body_params, node.hardcoded))
        func_args.extend(self.command_infra_arguments(node, self.include_raw_body(body_params)))
        args_str = SEP1 + f",{SEP1}".join(func_args) + "," + NL

        # only path parameters may be required, so look there
        any_required = any(param.get(OasField.REQUIRED) for param in path_params)
        if self.no_arg_help and any_required:
            command_args.append("no_args_is_help=True")

        # only include short_help if available
        short_help = self.op_short_help(op)
        if short_help:
            command_args.append(f'short_help="{short_help}"')

        logger.debug(f"{func_name}({len(path_params)} path, {len(query_params)} query, {len(body_params)} body)")
        self.check_missing_path_parameters(node.identifier, path, path_params)
        self.check_unknown_types(node.identifier, func_args)
        self.check_duplicates(node.identifier, func_args)

        hardcoded_values = self.initialize_hardcoded(node.hardcoded)
        user_header_init = ""
        user_header_arg = ""
        if header_params:
            user_header_arg = ", **user_headers"
            lines = ["user_headers = {}"]
            for p in header_params:
                name = p.get(OasField.NAME)
                var_name = self.variable_name(name)
                lines.append(f"if {var_name} is not None:")
                lines.append(f"    user_headers[{quoted(name)}] = {var_name}")
            user_header_init = NL + SEP1 + SEP1.join(lines) + NL

        return f"""
{self.enum_definitions(path_params, query_params + header_params, body_params)}
@app.command({', '.join(command_args)})
def {func_name}({args_str}) -> None:
    {self.op_doc_string(op)}# handler for {node.identifier}: {method} {path}
    _l.init_logging(_log_level){deprecation_warning}{hardcoded_values}{user_header_init}
    headers = _r.request_headers(_api_key{self.op_content_header(op)}{user_header_arg})
    url = _r.create_url({self.op_url_params(path)}){self.pagination_creation(node)}{columns}
    missing = {self.op_check_missing(query_params + header_params, body_params)}
    if missing:
        _e.handle_exceptions(_e.MissingRequiredError(missing))

    params = {self.op_param_formation(query_params)}{self.op_body_formation(body_params)}

    try:
        data = _r.{req_func}({', '.join(req_args)}){self.hidden(node)}{self.allowed(node)}{self.summary_display(node)}
        display(data, _out_fmt, _out_style{"" if not columns else ", columns=columns"})
    except Exception as ex:  # noqa: BLE001
        _e.handle_exceptions(ex)
"""

    def tree_data(self, node: LayoutNode) -> dict[str, Any]:
        """Get the tree data for the specifed node."""
        data = {
            TreeField.NAME.value: node.command,
            TreeField.DESCRIPTION.value: node.description
        }

        operations = []
        for item in node.operations():
            op = self.operations.get(item.identifier)
            child = {
                TreeField.NAME.value: item.command,
                TreeField.OP_ID.value: item.identifier,
                TreeField.FUNC.value: self.function_name(item.identifier),
                TreeField.METHOD.value: op.get(OasField.X_METHOD).upper(),
                TreeField.PATH.value: op.get(OasField.X_PATH),
                TreeField.HELP.value: self.op_short_help(op),
            }
            operations.append(child)

        for item in node.subcommands():
            operations.append({TreeField.NAME.value: item.command, TreeField.SUB_CMD.value: item.identifier})

        data[TreeField.OPERATIONS.value] = operations

        return data

    def get_tree_map(self, node: LayoutNode) -> dict[str, Any]:
        """Get the tree data in a "flat" format for more readable representation in file."""
        result = {node.identifier: self.tree_data(node)}
        for sub in node.subcommands():
            result.update(self.get_tree_map(sub))
        return result

    def get_tree_yaml(self, node: LayoutNode) -> str:
        """Get the layout YAML text for the node (including children)."""
        data = self.get_tree_map(node)
        return yaml.dump(data, indent=2, sort_keys=True)

    def tree_function(self, node: LayoutNode) -> str:
        """Generate the function to show subcommands."""
        return f'''
@app.command("commands", short_help="Display commands tree for {node.command} sub-commands")
def show_commands(
    display_opt: _a.TreeDisplayOption = _a.TreeDisplay.HELP,
    depth: _a.MaxDepthOption = 5,
    search: _a.TreeSearchOption = None,
) -> None:
    """Show {node.command} sub-commands.

    The '*' denotes a sub-command with other sub-commands, but no direct actions.
    """
    path = Path(__file__).parent / "tree.yaml"
    _t.tree(path.as_posix(), "{node.identifier}", display_opt, depth, search)
'''

    def generate_files(self, node: LayoutNode, directory: str) -> None:
        """Generate CLI modules and the command tree for the layout node."""
        self.generate_node(node, directory)
        self.generate_tree_file(node, directory)

    def generate_node(self, node: LayoutNode, directory: str) -> None:
        """Create a file/module for the current node, and recursively goes through sub-commands."""
        module_name = to_snake_case(node.identifier)
        logger.info(f"Generating {module_name} module")
        operations = node.operations()
        text = self.shebang()
        text += self.copyright
        text += self.standard_imports(bool(operations), include_json=self.module_uses_raw_body(operations))
        text += self.subcommand_imports(node)
        text += self.app_definition(node)
        text += self.tree_function(node)
        for command in operations:
            text += self.function_definition(command)
        text += self.main()

        filename = os.path.join(directory, module_name + ".py")
        with open(filename, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(text)
        os.chmod(filename, 0o755)

        for command in node.subcommands():
            self.generate_node(command, directory)

    def generate_tree_file(self, node: LayoutNode, directory: str) -> None:
        """Create the YAML file."""
        filename = os.path.join(directory, "tree.yaml")
        with open(filename, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(self.copyright)
            fp.write(self.get_tree_yaml(node))
