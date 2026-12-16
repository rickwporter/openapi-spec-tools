import os
from unittest import mock

import pytest

MAX_WIDTH = 1000

@pytest.fixture
def cli_terminal_width_env():
    env = {
        "TERMINAL_WIDTH": str(MAX_WIDTH),
    }
    with mock.patch.dict(os.environ, env, clear=True):
         yield
