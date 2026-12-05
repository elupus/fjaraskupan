from dataclasses import replace
from fjaraskupan import State

def test_parse_announce():
    state = State().replace_from_manufacture_data(b"HOODFJAR\x00\x00\x00\x00\x00\x00\x00")

    assert state == State(
        light_on=False,
        after_cooking_fan_speed=0,
        after_cooking_on=False,
        carbon_filter_available=False,
        fan_speed=0,
        grease_filter_full=False,
        carbon_filter_full=False,
        dim_level=0,
        periodic_venting=0,
        periodic_venting_on=False
    )

    state = State().replace_from_manufacture_data(b"HOODFJAR\x01\x02\x00\x00\x00\x30\x04")
    assert state == State(
        light_on=False,
        after_cooking_fan_speed=2,
        after_cooking_on=False,
        carbon_filter_available=False,
        fan_speed=1,
        grease_filter_full=False,
        carbon_filter_full=False,
        dim_level=0x30,
        periodic_venting=0x04,
        periodic_venting_on=False
    )

    state = State().replace_from_manufacture_data(b"HOODFJAR\x01\x02\x01\x00\x00\x30\x00")
    assert state == replace(state, light_on=True)

    state = State().replace_from_manufacture_data(b"HOODFJAR\x01\x02\x03\x00\x00\x30\x00")
    assert state == replace(state, after_cooking_on=True)

    state = State().replace_from_manufacture_data(b"HOODFJAR\x01\x02\x07\x00\x00\x30\x00")
    assert state == replace(state, periodic_venting_on=True)

    state = State().replace_from_manufacture_data(b"HOODFJAR\x01\x02\x07\x01\x00\x30\x00")
    assert state == replace(state, grease_filter_full=True)

    state = State().replace_from_manufacture_data(b"HOODFJAR\x01\x02\x07\x03\x00\x30\x00")
    assert state == replace(state, carbon_filter_full=True)

    state = State().replace_from_manufacture_data(b"HOODFJAR\x01\x02\x07\x07\x00\x30\x00")
    assert state == replace(state, carbon_filter_available=True)



def test_parse_rx():
    state = State().replace_from_tx_char(b"12340_____00000")

    assert state == State(
        light_on=False,
        after_cooking_fan_speed=0,
        after_cooking_on=False,
        carbon_filter_available=False,
        fan_speed=0,
        grease_filter_full=False,
        carbon_filter_full=False,
        dim_level=0,
        periodic_venting=0,
        periodic_venting_on=False
    )

    state = State().replace_from_tx_char(b"12348_____00000")
    assert state == replace(state, fan_speed=8)

    state = State().replace_from_tx_char(b"12348_____10000")
    assert state == replace(state, dim_level=100)

    state = State().replace_from_tx_char(b"12348_____10100")
    assert state == replace(state, dim_level=0)

    state = State().replace_from_tx_char(b"12348_____10059")
    assert state == replace(state, periodic_venting=59)

    state = State().replace_from_tx_char(b"12348_____10061")
    assert state == replace(state, periodic_venting=0)


class _FakeServices:
    def __init__(self, chars):
        self._chars = chars

    def get_characteristic(self, uuid):
        return uuid if str(uuid) in self._chars else None


class _FakeClient:
    def __init__(self, chars):
        self._chars = chars
        self.services = _FakeServices(chars)

    async def read_gatt_char(self, char):
        return bytearray(self._chars[str(char)])


def test_read_device_info():
    import asyncio
    from fjaraskupan import Device, DeviceInfo

    device = Device("00:00:00:00:00:00")
    device._client = _FakeClient({
        "00002a29-0000-1000-8000-00805f9b34fb": b"u-blox",
        "00002a24-0000-1000-8000-00805f9b34fb": b"NINA-B1",
        "00002a26-0000-1000-8000-00805f9b34fb": b"5.0.0-011\x00",
        "00002a28-0000-1000-8000-00805f9b34fb": b"5.0.0-011",
    })

    info = asyncio.run(device.read_device_info())
    assert info == DeviceInfo(
        manufacturer="u-blox",
        model="NINA-B1",
        firmware_revision="5.0.0-011",
        software_revision="5.0.0-011",
    )


class _FakeCacheClient:
    def __init__(self, chars=("23123e0a-1ad6-43a6-96ac-06f57995330d",)):
        self.services = _FakeServices({char: b"" for char in chars})
        self.cleared = False
        self.disconnected = False

    async def clear_cache(self):
        self.cleared = True
        return True

    async def disconnect(self):
        self.disconnected = True

    async def write_gatt_char(self, char, data, response):
        from bleak.exc import BleakError
        if self.services.get_characteristic(char) is None:
            raise BleakError(f"Characteristic {char} was not found!")

    async def __aexit__(self, *args):
        await self.disconnect()


def _patch_connections(monkeypatch, clients):
    import fjaraskupan

    created = []

    async def fake_establish(client_class, device, name):
        client = clients.pop(0)
        created.append(client)
        return client

    monkeypatch.setattr(fjaraskupan, "establish_connection", fake_establish)
    return created


def test_clear_cache_on_first_connect(monkeypatch):
    import asyncio
    from bleak.backends.device import BLEDevice
    from fjaraskupan import Device

    created = _patch_connections(
        monkeypatch, [_FakeCacheClient(), _FakeCacheClient(), _FakeCacheClient()]
    )
    ble_device = BLEDevice("00:00:00:00:00:00", "COOKERHOOD_FJAR", None)
    device = Device("00:00:00:00:00:00", disconnect_delay=0)

    async def run():
        async with device.connect(ble_device):
            pass
        async with device.connect(ble_device):
            pass

    asyncio.run(run())

    # First connect: clear + reconnect. Second connect: plain.
    assert len(created) == 3
    assert created[0].cleared and created[0].disconnected
    assert not created[1].cleared
    assert not created[2].cleared


def test_no_clear_when_disabled(monkeypatch):
    import asyncio
    from bleak.backends.device import BLEDevice
    from fjaraskupan import Device

    created = _patch_connections(monkeypatch, [_FakeCacheClient()])
    ble_device = BLEDevice("00:00:00:00:00:00", "COOKERHOOD_FJAR", None)
    device = Device("00:00:00:00:00:00", disconnect_delay=0, clear_cache_on_first_connect=False)

    async def run():
        async with device.connect(ble_device):
            pass

    asyncio.run(run())
    assert len(created) == 1
    assert not created[0].cleared


def test_clear_cache_after_missing_characteristic(monkeypatch):
    import asyncio
    import pytest
    from bleak.backends.device import BLEDevice
    from fjaraskupan import Device, FjaraskupanWriteError

    created = _patch_connections(
        monkeypatch, [_FakeCacheClient(chars=()), _FakeCacheClient(), _FakeCacheClient()]
    )
    ble_device = BLEDevice("00:00:00:00:00:00", "COOKERHOOD_FJAR", None)
    device = Device("00:00:00:00:00:00", disconnect_delay=0, clear_cache_on_first_connect=False)

    async def run():
        async with device.connect(ble_device):
            with pytest.raises(FjaraskupanWriteError):
                await device.send_command("Luft-Aus")
        async with device.connect(ble_device):
            await device.send_command("Luft-Aus")

    asyncio.run(run())
    # Stale services cached: next connect clears and rediscovers.
    assert len(created) == 3
    assert created[1].cleared
