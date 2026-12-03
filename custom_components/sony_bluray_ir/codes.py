"""Sony SIRC IR codes for Sony Blu-ray players.

Sony Blu-ray players (BDP-S, BDP-BX, UBP-X and similar, from 2009 on) use
20-bit Sony SIRC on a single address: device 26, extended (sub)device 226,
which together make the 13-bit address 0x1C5A.

Sources: the UBP-X700 remote capture in infrared-protocols (the codes Home
Assistant's ``sony_infrared`` Blu-ray support uses), the irdb database
(``Sony/Bluray player/26,226.csv``) and Flipper-IRDB captures of 14 Sony
Blu-ray remotes. They agree on every key mapped here, except the discrete
power on/off codes, which follow Sony's usual numbering but are unconfirmed.

Sony devices only accept a command after seeing the same frame several
times, so every command is sent as three consecutive frames, just like a
short press on the original remote.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, unique
from typing import override

from infrared_protocols.commands import Command
from infrared_protocols.commands.sony import SonyCommand

SIRC_FRAMES_PER_COMMAND = 3

BLURAY_ADDRESS = 0x1C5A
BLURAY_ADDRESS_BITS = 13
_ADDR_BD = (BLURAY_ADDRESS, BLURAY_ADDRESS_BITS)


@dataclass(frozen=True, slots=True)
class SircFrame:
    """A decoded Sony SIRC frame."""

    address: int
    address_bits: int
    command: int


class SonyRepeatedCommand(SonyCommand):
    """A Sony SIRC command sent as several identical frames.

    Older infrared-protocols releases have no repeat support on SonyCommand,
    so the repetition is done here to work on every supported HA version.
    """

    def __init__(
        self,
        *,
        address: int,
        address_bits: int,
        command: int,
        frames: int = SIRC_FRAMES_PER_COMMAND,
    ) -> None:
        """Initialize the command."""
        super().__init__(address=address, address_bits=address_bits, command=command)
        self.frames = frames

    @override
    def get_raw_timings(self) -> list[int]:
        """Return the raw timings of all frames."""
        return super().get_raw_timings() * self.frames


@unique
class SonyBlurayCode(Enum):
    """Sony Blu-ray IR codes as (address, address_bits, command)."""

    # Power
    POWER = (*_ADDR_BD, 0x15)
    # Discrete codes, unconfirmed: Sony's usual power on/off numbers.
    POWER_ON = (*_ADDR_BD, 0x2E)
    POWER_OFF = (*_ADDR_BD, 0x2F)
    EJECT = (*_ADDR_BD, 0x16)

    # Transport
    PLAY = (*_ADDR_BD, 0x1A)
    PAUSE = (*_ADDR_BD, 0x19)
    STOP = (*_ADDR_BD, 0x18)
    REWIND = (*_ADDR_BD, 0x1B)
    FAST_FORWARD = (*_ADDR_BD, 0x1C)
    PREVIOUS = (*_ADDR_BD, 0x57)
    NEXT = (*_ADDR_BD, 0x56)

    # Menus and navigation
    TOP_MENU = (*_ADDR_BD, 0x2C)
    POP_UP_MENU = (*_ADDR_BD, 0x29)
    HOME = (*_ADDR_BD, 0x42)
    OPTIONS = (*_ADDR_BD, 0x3F)
    RETURN = (*_ADDR_BD, 0x43)
    UP = (*_ADDR_BD, 0x39)
    DOWN = (*_ADDR_BD, 0x3A)
    LEFT = (*_ADDR_BD, 0x3B)
    RIGHT = (*_ADDR_BD, 0x3C)
    OK = (*_ADDR_BD, 0x3D)

    # Disc and info
    DISPLAY = (*_ADDR_BD, 0x41)
    SUBTITLE = (*_ADDR_BD, 0x63)
    AUDIO = (*_ADDR_BD, 0x64)

    # Colour keys
    RED = (*_ADDR_BD, 0x67)
    GREEN = (*_ADDR_BD, 0x68)
    YELLOW = (*_ADDR_BD, 0x69)
    BLUE = (*_ADDR_BD, 0x66)

    # Network keys (not on every remote)
    NETFLIX = (*_ADDR_BD, 0x4B)
    SEN = (*_ADDR_BD, 0x4C)
    FAVORITES = (*_ADDR_BD, 0x5E)

    # Digits
    NUM_1 = (*_ADDR_BD, 0x00)
    NUM_2 = (*_ADDR_BD, 0x01)
    NUM_3 = (*_ADDR_BD, 0x02)
    NUM_4 = (*_ADDR_BD, 0x03)
    NUM_5 = (*_ADDR_BD, 0x04)
    NUM_6 = (*_ADDR_BD, 0x05)
    NUM_7 = (*_ADDR_BD, 0x06)
    NUM_8 = (*_ADDR_BD, 0x07)
    NUM_9 = (*_ADDR_BD, 0x08)
    NUM_0 = (*_ADDR_BD, 0x09)

    @property
    def frame(self) -> SircFrame:
        """Return the SIRC frame of this code."""
        address, address_bits, command = self.value
        return SircFrame(address, address_bits, command)

    def to_command(self) -> Command:
        """Build the IR command for this code."""
        address, address_bits, command = self.value
        return SonyRepeatedCommand(
            address=address, address_bits=address_bits, command=command
        )

    @classmethod
    def from_frame(cls, frame: SircFrame) -> SonyBlurayCode | None:
        """Return the code matching a decoded frame, if any."""
        return _FRAME_TO_CODE.get(frame)


_FRAME_TO_CODE: dict[SircFrame, SonyBlurayCode] = {
    code.frame: code for code in SonyBlurayCode
}

BLURAY_ADDRESSES: frozenset[tuple[int, int]] = frozenset({_ADDR_BD})

# SIRC decoding tolerances, in microseconds.
_LEADER_MIN, _LEADER_MAX = 1800, 3000
_SPACE_MIN, _SPACE_MAX = 300, 1000
_ZERO_MIN, _ZERO_MAX = 300, 900
_ONE_MIN, _ONE_MAX = 900, 1600
_VALID_BIT_COUNTS = (12, 15, 20)


def decode_sirc(timings: list[int]) -> SircFrame | None:
    """Decode the first valid Sony SIRC frame found in raw timings.

    Accepts signed (mark positive, space negative) or unsigned timings.
    """
    values = [abs(value) for value in timings]
    length = len(values)
    for start in range(length):
        if not _LEADER_MIN <= values[start] <= _LEADER_MAX:
            continue
        bits: list[int] = []
        pos = start + 1
        while (
            len(bits) < 20
            and pos + 1 < length
            and _SPACE_MIN <= values[pos] <= _SPACE_MAX
        ):
            mark = values[pos + 1]
            if _ZERO_MIN <= mark < _ZERO_MAX:
                bits.append(0)
            elif _ONE_MIN <= mark <= _ONE_MAX:
                bits.append(1)
            else:
                break
            pos += 2
        if len(bits) not in _VALID_BIT_COUNTS:
            continue
        # The frame must be followed by a gap (or end of capture), otherwise
        # this is a longer frame that failed to decode.
        if pos < length and values[pos] <= _SPACE_MAX:
            continue
        command = sum(bit << idx for idx, bit in enumerate(bits[:7]))
        address = sum(bit << idx for idx, bit in enumerate(bits[7:]))
        return SircFrame(address, len(bits) - 7, command)
    return None
