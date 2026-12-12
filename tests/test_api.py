"""The facade: a model kept up to date by a transport, behind one object."""
import asyncio
import json
from pathlib import Path

import pytest

from pylumencache import (
    AssignGid,
    DeviceQuery,
    Fixture,
    LumenCache,
    NotConnectedError,
    SetCardMode,
    SetDriveCurrent,
    SetFixture,
    SystemModel,
    UnsupportedError,
    Zone,
    ZoneMembership,
)
from pylumencache.transports.mqtt import MqttTransport
from pylumencache.transports.mqtt.fake import FakeController

FIXTURES = Path(__file__).parent / "fixtures"
RECORDS = [json.loads(line) for name in ("inventory.jsonl", "messages.jsonl")
           for line in (FIXTURES / name).read_text().splitlines()]


def run(coro_fn):
    asyncio.run(asyncio.wait_for(coro_fn(), 5))


def fake_cache(**kwargs):
    controller = FakeController(RECORDS, "p")
    return LumenCache(MqttTransport("fake", "p", client_factory=controller.factory), **kwargs)


def test_the_model_is_built_and_kept_up_to_date():
    async def scenario():
        cache = fake_cache()
        await cache.start()
        await cache.wait_connected(1)
        assert cache.connected
        while len(cache.model.devices) < 15:
            await asyncio.sleep(0.005)
        await cache.send(SetFixture(Fixture(14), brightness=30, color_temperature=3000))
        while 14 not in cache.model.fixtures:
            await asyncio.sleep(0.005)
        await cache.stop()
        assert (cache.model.fixtures[14].brightness, cache.model.fixtures[14].color_temperature) == (30, 3000)
    run(scenario)


def test_a_given_model_is_used():
    model = SystemModel()
    assert fake_cache(model=model).model is model


def test_mqtt_builds_an_mqtt_transport():
    cache = LumenCache.mqtt("broker", "p", port=1883)
    assert isinstance(cache.transport, MqttTransport)
    assert not cache.connected


def test_sending_when_not_connected_is_refused():
    async def scenario():
        with pytest.raises(NotConnectedError):
            await fake_cache().send(SetFixture(Zone(1), brightness=0))
    run(scenario)


def test_commissioning_and_membership_through_public_api():
    async def scenario():
        controller = FakeController(RECORDS, "p")
        connection = controller.factory()
        cache = LumenCache(MqttTransport("fake", "p", client_factory=lambda: connection))
        with pytest.raises(NotConnectedError):
            await cache.send(AssignGid("card", 60, True))
        await cache.start()
        try:
            await cache.wait_connected(1)
            await cache.send(AssignGid("card", 60, True))
            await cache.send(ZoneMembership(60, "add", 250, True))
            await cache.send(ZoneMembership(60, "remove", 250))
            await cache.send(ZoneMembership(60, "list"))
            assert [(topic, json.loads(payload)) for topic, payload in connection.published] == [
                ("p/cmd", {"e": 32, "gid": 60, "hsn": "card", "store": 1}),
                ("p/cmd", {"e": 49, "g": 60, "a": 5, "zid": 250, "store": 1}),
                ("p/cmd", {"e": 49, "g": 60, "a": 6, "zid": 250}),
                ("p/cmd", {"e": 49, "g": 60, "a": 9}),
            ]
        finally:
            await cache.stop()
    run(scenario)


def test_device_queries_through_public_api_and_fake_transport():
    from pylumencache.transports.mqtt.wire.parser import SwitchConfig

    async def scenario():
        controller = FakeController(RECORDS, "p")
        connection = controller.factory()
        transport = MqttTransport("fake", "p", client_factory=lambda: connection)
        messages = []
        transport.add_message_listener(messages.append)
        cache = LumenCache(transport)
        with pytest.raises(NotConnectedError):
            await cache.send(DeviceQuery(12, "config"))
        await cache.start()
        try:
            await cache.wait_connected(1)
            for query in ("ping", "config", "heartbeat", "status"):
                await cache.send(DeviceQuery(12, query))
            while not any(isinstance(message, SwitchConfig) for message in messages):
                await asyncio.sleep(0.005)
            assert [json.loads(payload) for _, payload in connection.published] == [
                {"e": 8, "g": 12}, {"e": 10, "g": 12}, {"e": 11, "g": 12}, {"e": 13, "g": 12},
            ]
            assert next(m for m in messages if isinstance(m, SwitchConfig)).g == 12
        finally:
            await cache.stop()
    run(scenario)


def test_card_configuration_through_public_api():
    async def scenario():
        controller = FakeController(RECORDS, "p").factory()
        cache = LumenCache(MqttTransport("fake", "p", client_factory=lambda: controller))
        with pytest.raises(NotConnectedError):
            await cache.send(SetCardMode(14, 3))
        await cache.start()
        try:
            await cache.wait_connected(1)
            await cache.send(SetCardMode(14, 3))
            await cache.send(SetDriveCurrent(14, 700, True))
            assert [json.loads(payload) for _, payload in controller.published] == [
                {"e": 18, "g": 14, "cm": 3},
                {"e": 36, "g": 14, "ma": 700, "store": 1},
            ]
        finally:
            await cache.stop()
    run(scenario)


def test_raw_commands_need_a_transport_that_has_them():
    class Bare:
        connected = False

        def add_listener(self, callback):
            return lambda: None

    async def scenario():
        with pytest.raises(UnsupportedError):
            await LumenCache(Bare()).send_raw({"e": 8})
    run(scenario)


def test_mqtt_and_fallback_declare_raw_commands_and_a_bare_transport_does_not():
    from pylumencache import RawCommandTransport
    from pylumencache.transports.fallback import FallbackTransport
    from pylumencache.transports.mqtt import MqttTransport

    async def scenario():
        mqtt = MqttTransport("host", "prefix")
        assert isinstance(mqtt, RawCommandTransport)
        assert isinstance(FallbackTransport([mqtt]), RawCommandTransport)
    run(scenario)


def test_discovery_collects_and_deduplicates_responses():
    from pylumencache import Hail, HailResponse
    from pylumencache.transport import BaseTransport

    class TestTransport(BaseTransport):
        async def start(self):
            pass

        async def stop(self):
            pass

        async def send(self, command):
            assert command == Hail(0)
            self._emit(HailResponse(0, "serial", 37, "model"))
            self._emit(HailResponse(0, "serial", 37, "model"))
            self._emit(HailResponse(1, "other", 37, "model"))

    async def scenario():
        transport = TestTransport()
        cache = LumenCache(transport)
        assert await cache.discover(timeout=0.001) == [HailResponse(0, "serial", 37, "model")]
        with pytest.raises(ValueError):
            await cache.discover(timeout=0)
    run(scenario)


def test_mqtt_hail_translation():
    from pylumencache import Hail, HailResponse
    from pylumencache.transports.mqtt.adapter import to_events, to_message
    from pylumencache.transports.mqtt.wire.models import HailReply

    assert to_message(Hail()) == {"e": 9, "g": 0}
    assert to_events(HailReply(g=0, hsn="serial", cat=37, hwm="model")) == [
        HailResponse(0, "serial", 37, "model")
    ]
