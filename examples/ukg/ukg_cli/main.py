#!/usr/bin/env python3
# Copyright 2026
#
# Hand-written entry point. Spec packages under this directory are generated.

"""UKG CLI.

Each OpenAPI spec is generated into its own sub-package. This module mounts
those packages and builds the command tree by splicing their trees together.
"""

from pathlib import Path

import typer
from rich.panel import Panel
from rich_objects import console_factory

from ukg_cli.accruals import _arguments as _a
from ukg_cli.accruals import _tree as _t
from ukg_cli.accruals.main import app as accruals_app
from ukg_cli.benefits.main import app as benefits_app
from ukg_cli.employees.main import app as employees_app
from ukg_cli.organization.main import app as organization_app
from ukg_cli.payroll.main import app as payroll_app
from ukg_cli.personnel_actions.main import app as personnel_actions_app
from ukg_cli.scheduling.main import app as scheduling_app
from ukg_cli.timekeeping.main import app as timekeeping_app

# command, package directory, generated Typer app, help shown on `ukg --help`
SPECS = (
    ("accruals", "accruals", accruals_app, "Accrual balances and transactions"),
    ("benefits", "benefits", benefits_app, "Benefits enrollment and plan information"),
    ("employees", "employees", employees_app, "Employee records and demographic data"),
    ("organization", "organization", organization_app, "Departments, locations, and cost centers"),
    ("payroll", "payroll", payroll_app, "Payroll data and check history"),
    ("personnel-actions", "personnel_actions", personnel_actions_app, "Job changes, status changes, and employment actions"),
    ("scheduling", "scheduling", scheduling_app, "Shifts, schedules, and schedule management"),
    ("timekeeping", "timekeeping", timekeeping_app, "Punches, time entries, and timecards"),
)

app = typer.Typer(no_args_is_help=True, help="UKG Pro HCM and Workforce Management APIs")
for _command, _directory, _sub_app, _summary in SPECS:
    app.add_typer(_sub_app, name=_command, help=_summary)


@app.command("commands", short_help="Display commands tree for main sub-commands")
def show_commands(
    display_opt: _a.TreeDisplayOption = _a.TreeDisplay.HELP,
    depth: _a.MaxDepthOption = 5,
    search: _a.TreeSearchOption = None,
) -> None:
    """Show main sub-commands.

    The '*' denotes a sub-command with other sub-commands, but no direct actions.
    Each group is spliced from that spec package's generated tree.
    """
    items = {
        command: (Path(__file__).parent / directory / "tree.yaml").as_posix()
        for command, directory, _sub_app, _summary in SPECS
    }
    node = _t.splice_tree("UKG Pro HCM and Workforce Management APIs", items)
    console = console_factory()
    if search and not node.contains(search):
        console.print(f"No '{search}' matches found.")
        return

    table = _t.create_tree_table(node, display_opt, depth, search)
    panel = Panel(table, border_style="dim", title="Command Tree", title_align="left")
    console.print(panel)


if __name__ == "__main__":
    app()
