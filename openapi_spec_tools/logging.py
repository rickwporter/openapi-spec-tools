"""Logging utilities."""
import logging

from openapi_spec_tools.constants import LOG_CLASS


def get_logger(name: str) -> logging.Logger:
    """Return a logger with the package prefix shortened.

    For example, `openapi_spec_tools.utils` becomes `oas.utils`.
    """
    log_name = name.replace(__package__, LOG_CLASS)
    return logging.getLogger(log_name)
