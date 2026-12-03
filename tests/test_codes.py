"""Tests for the Sony SIRC encoding and decoding."""

from infrared_protocols.commands.sony import SonyCommand
import pytest

from custom_components.sony_bluray_ir.codes import (
    BLURAY_ADDRESS,
    BLURAY_ADDRESS_BITS,
    SIRC_FRAMES_PER_COMMAND,
    SircFrame,
    SonyBlurayCode,
    decode_sirc,
)

# The UBP-X700 capture used by Home Assistant's sony_infrared Blu-ray support
# (infrared-protocols, codes/sony/bluray.py).
UBP_X700_CODES = {
    "POWER": 0x15,
    "EJECT": 0x16,
    "RED": 0x67,
    "GREEN": 0x68,
    "YELLOW": 0x69,
    "BLUE": 0x66,
    "TOP_MENU": 0x2C,
    "POP_UP_MENU": 0x29,
    "RETURN": 0x43,
    "OPTIONS": 0x3F,
    "UP": 0x39,
    "DOWN": 0x3A,
    "LEFT": 0x3B,
    "RIGHT": 0x3C,
    "OK": 0x3D,
    "HOME": 0x42,
    "REWIND": 0x1B,
    "PLAY": 0x1A,
    "FAST_FORWARD": 0x1C,
    "PREVIOUS": 0x57,
    "PAUSE": 0x19,
    "STOP": 0x18,
    "NEXT": 0x56,
    "SUBTITLE": 0x63,
    "AUDIO": 0x64,
    "DISPLAY": 0x41,
}

# irdb codes/Sony/Bluray player/26,226.csv (Sony20, device 26, subdevice 226).
IRDB_CODES = {
    **{f"NUM_{(i + 1) % 10}": i for i in range(10)},
    "NETFLIX": 75,
    "SEN": 76,
}


def test_address_is_irdb_device_26_subdevice_226() -> None:
    """Test the 13-bit address is device 26 with extended device 226."""
    assert BLURAY_ADDRESS_BITS == 13
    assert BLURAY_ADDRESS == 26 | (226 << 5)


@pytest.mark.parametrize(
    ("name", "command"), [*UBP_X700_CODES.items(), *IRDB_CODES.items()]
)
def test_codes_match_sources(name: str, command: int) -> None:
    """Test codes against the UBP-X700 capture and irdb."""
    assert SonyBlurayCode[name].value == (BLURAY_ADDRESS, BLURAY_ADDRESS_BITS, command)


def test_all_codes_on_bluray_address() -> None:
    """Test every code uses the Blu-ray address."""
    for code in SonyBlurayCode:
        assert code.value[:2] == (BLURAY_ADDRESS, BLURAY_ADDRESS_BITS), code


def test_power_matches_ubp_x700_capture() -> None:
    """Test power encodes to the frame from the infrared-protocols tests."""
    expected_frame = [
        2400, -600, 1200, -600, 600, -600, 1200, -600, 600,
        -600, 1200, -600, 600, -600, 600, -600, 600, -600,
        1200, -600, 600, -600, 1200, -600, 1200, -600, 600,
        -600, 1200, -600, 600, -600, 600, -600, 600, -600,
        1200, -600, 1200, -600, 1200, -12600,
    ]  # fmt: skip
    timings = SonyBlurayCode.POWER.to_command().get_raw_timings()
    assert timings == expected_frame * SIRC_FRAMES_PER_COMMAND
    assert sum(abs(value) for value in expected_frame) == 45000


def test_commands_match_library_encoder() -> None:
    """Test each frame is identical to the infrared-protocols encoder."""
    for code in SonyBlurayCode:
        address, address_bits, command = code.value
        single = SonyCommand(
            address=address, address_bits=address_bits, command=command
        ).get_raw_timings()
        assert code.to_command().get_raw_timings() == single * 3, code


@pytest.mark.parametrize("code", list(SonyBlurayCode))
def test_round_trip(code: SonyBlurayCode) -> None:
    """Test every code decodes back to itself."""
    frame = decode_sirc(code.to_command().get_raw_timings())
    assert frame == code.frame
    assert SonyBlurayCode.from_frame(frame) is code


@pytest.mark.parametrize(
    "timings",
    [[], [1, 2, 3, 4], [9000, -4500, 560, -560, 560], [2400, -600, 600, -20000]],
)
def test_decode_invalid(timings: list[int]) -> None:
    """Test non-SIRC signals are rejected."""
    assert decode_sirc(timings) is None


def test_decode_12_bit() -> None:
    """Test 12-bit frames (e.g. a Sony TV) are decoded."""
    timings = SonyCommand(address=1, address_bits=5, command=21).get_raw_timings()
    assert decode_sirc(timings) == SircFrame(1, 5, 21)
