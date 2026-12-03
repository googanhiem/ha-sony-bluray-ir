"""Tests for the media player following the physical remote."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest

from custom_components.sony_bluray_ir.codes import SonyBlurayCode, SonyRepeatedCommand
from custom_components.sony_bluray_ir.const import CONF_TRACK_PHYSICAL_REMOTE
from homeassistant.components.infrared import InfraredReceivedSignal
from homeassistant.const import (
    STATE_IDLE,
    STATE_OFF,
    STATE_ON,
    STATE_PAUSED,
    STATE_PLAYING,
    Platform,
)
from homeassistant.core import HomeAssistant

from .common import MockConfigEntry
from .conftest import MockInfraredReceiverEntity

ENTITY_ID = "media_player.sony_blu_ray_player"


@pytest.fixture
def platforms() -> list[Platform]:
    """Return the platforms to set up."""
    return [Platform.EVENT, Platform.MEDIA_PLAYER]


def _press(
    receiver: MockInfraredReceiverEntity,
    freezer: FrozenDateTimeFactory,
    code: SonyBlurayCode,
) -> None:
    """Press a key on the remote, far enough apart to not be a repeat."""
    freezer.tick(timedelta(seconds=1))
    address, address_bits, command = code.value
    timings = SonyRepeatedCommand(
        address=address, address_bits=address_bits, command=command
    ).get_raw_timings()
    receiver._handle_received_signal(InfraredReceivedSignal(timings=timings))


async def _press_keys(
    hass: HomeAssistant,
    receiver: MockInfraredReceiverEntity,
    freezer: FrozenDateTimeFactory,
    *codes: SonyBlurayCode,
) -> str:
    """Press keys in order and return the resulting media player state."""
    for code in codes:
        _press(receiver, freezer, code)
        await hass.async_block_till_done()
    return hass.states.get(ENTITY_ID).state


@pytest.mark.parametrize(
    ("codes", "expected_state"),
    [
        ((SonyBlurayCode.POWER,), STATE_OFF),
        ((SonyBlurayCode.POWER, SonyBlurayCode.POWER), STATE_ON),
        ((SonyBlurayCode.POWER_OFF,), STATE_OFF),
        ((SonyBlurayCode.POWER_OFF, SonyBlurayCode.POWER_ON), STATE_ON),
        ((SonyBlurayCode.PLAY,), STATE_PLAYING),
        ((SonyBlurayCode.PLAY, SonyBlurayCode.PAUSE), STATE_PAUSED),
        (
            (SonyBlurayCode.PLAY, SonyBlurayCode.PAUSE, SonyBlurayCode.PAUSE),
            STATE_PLAYING,
        ),
        ((SonyBlurayCode.PAUSE,), STATE_ON),
        ((SonyBlurayCode.PLAY, SonyBlurayCode.STOP), STATE_IDLE),
        ((SonyBlurayCode.PLAY, SonyBlurayCode.EJECT), STATE_IDLE),
        ((SonyBlurayCode.PLAY, SonyBlurayCode.HOME), STATE_PLAYING),
        # Keys other than power don't wake a player that is off.
        ((SonyBlurayCode.POWER, SonyBlurayCode.PLAY), STATE_OFF),
        ((SonyBlurayCode.PLAY, SonyBlurayCode.POWER), STATE_OFF),
    ],
)
@pytest.mark.usefixtures("init_integration")
async def test_remote_keys(
    hass: HomeAssistant,
    mock_infrared_receiver_entity: MockInfraredReceiverEntity,
    freezer: FrozenDateTimeFactory,
    codes: tuple[SonyBlurayCode, ...],
    expected_state: str,
) -> None:
    """Test remote keys update the assumed state."""
    state = await _press_keys(hass, mock_infrared_receiver_entity, freezer, *codes)
    assert state == expected_state


async def test_remote_ignored_when_not_tracking(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_infrared_receiver_entity: MockInfraredReceiverEntity,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test the media player ignores the remote with tracking turned off."""
    hass.config_entries.async_update_entry(
        init_integration, options={CONF_TRACK_PHYSICAL_REMOTE: False}
    )
    await hass.config_entries.async_reload(init_integration.entry_id)
    await hass.async_block_till_done()

    state = await _press_keys(
        hass, mock_infrared_receiver_entity, freezer, SonyBlurayCode.POWER
    )
    assert state == STATE_ON
    assert (
        hass.states.get("event.sony_blu_ray_player_received_command").attributes[
            "event_type"
        ]
        == "power"
    )
