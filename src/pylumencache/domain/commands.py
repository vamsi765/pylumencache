"""What a caller asks of a system, independent of any wire format."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .targets import Target


@dataclass(frozen=True)
class SetFixture:
    """Set a zone or a fixture. A brightness of 0 turns it off."""

    target: Target
    brightness: float   # percent, 0 to 100
    color_temperature: int | None = None   # kelvin
    fade: int | None = None   # ms


@dataclass(frozen=True)
class Hail:
    """Request replies from devices at a GID (zero by default)."""

    gid: int = 0


@dataclass(frozen=True)
class DeviceQuery:
    """Request a ping, configuration, heartbeat, or status; no response is guaranteed."""

    gid: int
    query: Literal["ping", "config", "heartbeat", "status"]

    def __post_init__(self) -> None:
        if type(self.gid) is not int or not 0 <= self.gid <= 65535:
            raise ValueError("GID must be an integer between 0 and 65535")
        if self.query not in ("ping", "config", "heartbeat", "status"):
            raise ValueError("invalid device query")


@dataclass(frozen=True)
class AssignGid:
    """Assign a device address by hardware serial; persistence is explicit."""

    serial_number: str
    gid: int
    persist: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.serial_number, str) or not self.serial_number.strip():
            raise ValueError("a nonempty serial number is required")
        if type(self.gid) is not int or not 1 <= self.gid <= 65534 or type(self.persist) is not bool:
            raise ValueError("a serial number and a GID between 1 and 65534 are required")


@dataclass(frozen=True)
class ZoneMembership:
    """Request a membership change, or request a device's zones (response not yet known)."""

    gid: int
    action: Literal["add", "remove", "list"]
    zone_id: int | None = None
    persist: bool = False

    def __post_init__(self) -> None:
        if type(self.gid) is not int or not 1 <= self.gid <= 65534 or type(self.persist) is not bool:
            raise ValueError("device GID must be between 1 and 65534")
        if self.action not in ("add", "remove", "list"):
            raise ValueError("invalid zone membership action")
        if self.action == "list":
            if self.zone_id is not None or self.persist:
                raise ValueError("listing takes no zone or persistence option")
        elif type(self.zone_id) is not int or not 1 <= self.zone_id <= 65534:
            raise ValueError("a zone ID between 1 and 65534 is required")


@dataclass(frozen=True)
class SetCardMode:
    """Set a socket card mode; mode meanings and persistence are not yet known."""

    gid: int
    mode: int

    def __post_init__(self) -> None:
        if type(self.gid) is not int or not 1 <= self.gid <= 65534:
            raise ValueError("device GID must be an integer between 1 and 65534")
        if type(self.mode) is not int or self.mode < 0:
            raise ValueError("mode must be a nonnegative integer")


@dataclass(frozen=True)
class SetDriveCurrent:
    """Set drive current in mA. The caller must verify safe limits for the hardware."""

    gid: int
    milliamps: int
    persist: bool = False

    def __post_init__(self) -> None:
        if type(self.gid) is not int or not 1 <= self.gid <= 65534:
            raise ValueError("device GID must be an integer between 1 and 65534")
        if type(self.milliamps) is not int or self.milliamps <= 0:
            raise ValueError("drive current must be a positive integer in milliamps")
        if type(self.persist) is not bool:
            raise ValueError("persist must be a boolean")


Command = SetFixture | Hail | AssignGid | ZoneMembership | DeviceQuery | SetCardMode | SetDriveCurrent
