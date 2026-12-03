"""Tests for the Sony Blu-ray IR media player."""

import pytest

from custom_components.sony_bluray_ir.codes import SonyBlurayCode, SonyRepeatedCommand
from custom_components.sony_bluray_ir.const import DOMAIN
from homeassistant.components.media_player import (
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    SERVICE_MEDIA_NEXT_TRACK,
    SERVICE_MEDIA_PAUSE,
    SERVICE_MEDIA_PLAY,
    SERVICE_MEDIA_PREVIOUS_TRACK,
    SERVICE_MEDIA_STOP,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    MediaPlayerEntityFeature,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    STATE_IDLE,
    STATE_OFF,
    STATE_ON,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_UNAVAILABLE,
    Platform,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .common import MockConfigEntry, mock_restore_cache
from .conftest import EMITTER_ENTITY_ID, MockInfraredEmitterEntity

ENTITY_ID = "media_player.sony_blu_ray_player"


@pytest.fixture
def platforms() -> list[Platform]:
    """Return the platforms to set up."""
    return [Platform.MEDIA_PLAYER]


async def _call(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN, service, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True
    )


@pytest.mark.usefixtures("init_integration")
async def test_entity(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Test the media player and its device."""
    state = hass.states.get(ENTITY_ID)
    assert state.state == STATE_ON
    assert state.attributes[ATTR_SUPPORTED_FEATURES] == (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
    )
    device = device_registry.async_get(entity_registry.async_get(ENTITY_ID).device_id)
    assert (device.manufacturer, device.model, device.name) == (
        "Sony",
        "UBP-X700",
        "Sony Blu-ray Player",
    )


@pytest.mark.parametrize(
    ("service", "expected_code", "expected_state"),
    [
        (SERVICE_TURN_OFF, SonyBlurayCode.POWER, STATE_OFF),
        (SERVICE_MEDIA_PLAY, SonyBlurayCode.PLAY, STATE_PLAYING),
        (SERVICE_MEDIA_PAUSE, SonyBlurayCode.PAUSE, STATE_PAUSED),
        (SERVICE_MEDIA_STOP, SonyBlurayCode.STOP, STATE_IDLE),
        (SERVICE_MEDIA_NEXT_TRACK, SonyBlurayCode.NEXT, STATE_ON),
        (SERVICE_MEDIA_PREVIOUS_TRACK, SonyBlurayCode.PREVIOUS, STATE_ON),
    ],
)
@pytest.mark.usefixtures("init_integration")
async def test_action_sends_code(
    hass: HomeAssistant,
    mock_infrared_emitter_entity: MockInfraredEmitterEntity,
    service: str,
    expected_code: SonyBlurayCode,
    expected_state: str,
) -> None:
    """Test each media player action sends the right IR code and sets the state."""
    await _call(hass, service)
    assert mock_infrared_emitter_entity.send_command_calls == [expected_code]
    assert hass.states.get(ENTITY_ID).state == expected_state


@pytest.mark.usefixtures("init_integration")
async def test_power_toggle_guarded_by_state(
    hass: HomeAssistant, mock_infrared_emitter_entity: MockInfraredEmitterEntity
) -> None:
    """Test Power is only sent when it moves the player the right way."""
    await _call(hass, SERVICE_TURN_ON)
    assert mock_infrared_emitter_entity.send_command_calls == []

    await _call(hass, SERVICE_TURN_OFF)
    await _call(hass, SERVICE_TURN_OFF)
    assert mock_infrared_emitter_entity.send_command_calls == [SonyBlurayCode.POWER]
    assert hass.states.get(ENTITY_ID).state == STATE_OFF

    await _call(hass, SERVICE_TURN_ON)
    assert mock_infrared_emitter_entity.send_command_calls == [
        SonyBlurayCode.POWER,
        SonyBlurayCode.POWER,
    ]
    assert hass.states.get(ENTITY_ID).state == STATE_ON


@pytest.mark.usefixtures("init_integration")
async def test_pause_not_sent_when_paused(
    hass: HomeAssistant, mock_infrared_emitter_entity: MockInfraredEmitterEntity
) -> None:
    """Test pausing twice sends Pause once, since a second press resumes."""
    await _call(hass, SERVICE_MEDIA_PAUSE)
    await _call(hass, SERVICE_MEDIA_PAUSE)
    assert mock_infrared_emitter_entity.send_command_calls == [SonyBlurayCode.PAUSE]
    assert hass.states.get(ENTITY_ID).state == STATE_PAUSED

    await _call(hass, SERVICE_MEDIA_PLAY)
    assert hass.states.get(ENTITY_ID).state == STATE_PLAYING


@pytest.mark.parametrize(
    "restored", [STATE_OFF, STATE_ON, STATE_IDLE, STATE_PLAYING, STATE_PAUSED]
)
@pytest.mark.usefixtures(
    "mock_infrared_emitter_entity",
    "mock_infrared_receiver_entity",
    "mock_code_to_command",
)
async def test_restore_state(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, restored: str
) -> None:
    """Test the assumed state is restored after a restart."""
    mock_restore_cache(hass, [State(ENTITY_ID, restored)])
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY_ID).state == restored


@pytest.mark.usefixtures(
    "mock_infrared_emitter_entity",
    "mock_infrared_receiver_entity",
    "mock_code_to_command",
)
async def test_restore_unavailable_state(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test a state that isn't an assumed state is not restored."""
    mock_restore_cache(hass, [State(ENTITY_ID, STATE_UNAVAILABLE)])
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY_ID).state == STATE_ON


@pytest.mark.usefixtures("init_integration")
async def test_availability_follows_emitter(hass: HomeAssistant) -> None:
    """Test the media player follows the emitter availability."""
    hass.states.async_set(EMITTER_ENTITY_ID, STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY_ID).state == STATE_UNAVAILABLE


@pytest.mark.usefixtures("init_integration")
async def test_send_sirc(
    hass: HomeAssistant, mock_infrared_emitter_entity: MockInfraredEmitterEntity
) -> None:
    """Test sending an arbitrary SIRC code."""
    await hass.services.async_call(
        DOMAIN,
        "send_sirc",
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            "address": 0x1C5A,
            "address_bits": 13,
            "command": 0x53,
        },
        blocking=True,
    )
    [command] = mock_infrared_emitter_entity.send_command_calls
    assert isinstance(command, SonyRepeatedCommand)
    assert (command.address, command.address_bits, command.command) == (
        0x1C5A,
        13,
        0x53,
    )
    assert command.frames == 3


@pytest.mark.usefixtures("init_integration")
async def test_send_sirc_invalid(
    hass: HomeAssistant, mock_infrared_emitter_entity: MockInfraredEmitterEntity
) -> None:
    """Test an address too large for its bit width is rejected."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "send_sirc",
            {
                ATTR_ENTITY_ID: ENTITY_ID,
                "address": 0x1C5A,
                "address_bits": 8,
                "command": 1,
            },
            blocking=True,
        )
    assert mock_infrared_emitter_entity.send_command_calls == []


@pytest.mark.parametrize(
    "mock_config_entry",
    [
        MockConfigEntry(
            domain=DOMAIN,
            data={"infrared_receiver_entity_id": "infrared.test_ir_receiver"},
        )
    ],
)
@pytest.mark.usefixtures("init_integration")
async def test_no_emitter_no_media_player(hass: HomeAssistant) -> None:
    """Test no media player is created without an emitter."""
    assert hass.states.get(ENTITY_ID) is None
