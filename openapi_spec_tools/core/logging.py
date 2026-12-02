"""Logging utilities."""
import logging

from openapi_spec_tools.core.constants import LOG_CLASS


def get_logger(name: str) -> logging.Logger:
    """Return a logger with the package prefix shortened.

    For example, `openapi_spec_tools.core.utils` becomes `oas.core.utils`.
    """
    root_package = __package__.split(".", 1)[0]
    log_name = name.replace(root_package, LOG_CLASS)
    return logging.getLogger(log_name)
