import os
from tempfile import TemporaryDirectory

import pytest

# Pytest 9 no longer exports PYTEST_VERSION. Console helpers use it for a stable width.
os.environ.setdefault("PYTEST_VERSION", pytest.__version__)


@pytest.fixture
def temp_working_dir():
    orig = os.getcwd()
    with TemporaryDirectory() as temp_dir:
        os.chdir(temp_dir)
        yield temp_dir
        os.chdir(orig)
