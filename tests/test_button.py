"""Tests for the Sony Blu-ray IR buttons."""

import pytest

from custom_components.sony_bluray_ir.button import BUTTON_DESCRIPTIONS
from custom_components.sony_bluray_ir.codes import SonyBlurayCode
from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .common import MockConfigEntry
from .conftest import EMITTER_ENTITY_ID, MockInfraredEmitterEntity

PREFIX = "button.sony_blu_ray_player"


@pytest.fixture
def platforms() -> list[Platform]:
    """Return the platforms to set up."""
    return [Platform.BUTTON]


def test_every_code_has_a_button() -> None:
    """Test each remote key has exactly one button."""
    codes = [description.command_code for description in BUTTON_DESCRIPTIONS]
    assert len(codes) == len(set(codes))
    assert set(codes) == set(SonyBlurayCode)


@pytest.mark.usefixtures("init_integration")
async def test_entities_created(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test all buttons are registered, with rarely used ones disabled."""
    entries = er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )
    assert len(entries) == len(BUTTON_DESCRIPTIONS)
    disabled = {entry.entity_id for entry in entries if entry.disabled_by}
    assert disabled == {
        f"{PREFIX}_sen",
        f"{PREFIX}_favorites",
        *(f"{PREFIX}_{i}" for i in range(10)),
    }


@pytest.mark.parametrize(
    ("entity_id", "expected_code"),
    [
        (f"{PREFIX}_power", SonyBlurayCode.POWER),
        (f"{PREFIX}_power_on", SonyBlurayCode.POWER_ON),
        (f"{PREFIX}_power_off", SonyBlurayCode.POWER_OFF),
        (f"{PREFIX}_eject", SonyBlurayCode.EJECT),
        (f"{PREFIX}_top_menu", SonyBlurayCode.TOP_MENU),
        (f"{PREFIX}_pop_up_menu", SonyBlurayCode.POP_UP_MENU),
        (f"{PREFIX}_ok", SonyBlurayCode.OK),
        (f"{PREFIX}_fast_forward", SonyBlurayCode.FAST_FORWARD),
        (f"{PREFIX}_red", SonyBlurayCode.RED),
        (f"{PREFIX}_netflix", SonyBlurayCode.NETFLIX),
    ],
)
@pytest.mark.usefixtures("init_integration")
async def test_press_sends_code(
    hass: HomeAssistant,
    mock_infrared_emitter_entity: MockInfraredEmitterEntity,
    entity_id: str,
    expected_code: SonyBlurayCode,
) -> None:
    """Test pressing a button sends its IR code."""
    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True
    )
    assert mock_infrared_emitter_entity.send_command_calls == [expected_code]


@pytest.mark.usefixtures("init_integration")
async def test_availability_follows_emitter(hass: HomeAssistant) -> None:
    """Test buttons follow the emitter availability."""
    hass.states.async_set(EMITTER_ENTITY_ID, STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    assert hass.states.get(f"{PREFIX}_power").state == STATE_UNAVAILABLE
