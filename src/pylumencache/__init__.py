"""Unofficial Python client for LumenCache ReNetA lighting."""
from .api import LumenCache
from .domain.classify import fixture_for, fixture_type, register_model
from .domain.commands import (
    AssignGid,
    Command,
    DeviceQuery,
    Hail,
    SetCardMode,
    SetDriveCurrent,
    SetFixture,
    ZoneMembership,
)
from .domain.events import Event, HailResponse
from .domain.model import Category, Change, Device, FixtureState, PdmSocket, SystemModel
from .domain.targets import Fixture, Light, Target, TunableLight, Zone
from .transport import NotConnectedError, RawCommandTransport, Transport, UnsupportedError

__version__ = "0.3.0"

__all__ = [
    "AssignGid", "Category", "Change", "Command", "Device", "DeviceQuery", "Event", "Fixture", "FixtureState", "Hail",
    "HailResponse",
    "Light", "LumenCache",
    "NotConnectedError", "PdmSocket", "RawCommandTransport", "SetCardMode", "SetDriveCurrent", "SetFixture",
    "SystemModel", "Target", "Transport",
    "TunableLight", "UnsupportedError", "Zone", "ZoneMembership", "fixture_for", "fixture_type", "register_model",
]
