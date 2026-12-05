import pytest


def _not_mocked(*args, **kwargs):
    raise AssertionError("Connection not mocked in this test")


@pytest.fixture(autouse=True)
def establish_connection(mocker):
    mocker.patch(
        "fjaraskupan.BleakScanner.find_device_by_address", side_effect=_not_mocked
    )
    return mocker.patch("fjaraskupan.establish_connection", side_effect=_not_mocked)
