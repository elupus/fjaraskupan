from unittest.mock import patch

import pytest


def _not_mocked(*args, **kwargs):
    raise AssertionError("Connection not mocked in this test")


@pytest.fixture(autouse=True)
def find_device_by_address():
    with patch(
        "fjaraskupan.BleakScanner.find_device_by_address", side_effect=_not_mocked
    ) as mock:
        yield mock


@pytest.fixture(autouse=True)
def establish_connection():
    with patch("fjaraskupan.establish_connection", side_effect=_not_mocked) as mock:
        yield mock
