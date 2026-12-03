"""Button platform for the Sony Blu-ray IR integration."""

from dataclasses import dataclass
from typing import override

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.components.infrared import InfraredEmitterConsumerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .codes import SonyBlurayCode
from .const import CONF_INFRARED_ENTITY_ID
from .entity import SonyBlurayIrEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class SonyBlurayIrButtonEntityDescription(ButtonEntityDescription):
    """Describes a Sony Blu-ray IR button entity."""

    command_code: SonyBlurayCode


def _button(
    code: SonyBlurayCode, *, enabled: bool = True
) -> SonyBlurayIrButtonEntityDescription:
    key = code.name.lower()
    return SonyBlurayIrButtonEntityDescription(
        key=key,
        translation_key=key,
        command_code=code,
        entity_registry_enabled_default=enabled,
    )


BUTTON_DESCRIPTIONS: tuple[SonyBlurayIrButtonEntityDescription, ...] = (
    _button(SonyBlurayCode.POWER),
    # Unconfirmed discrete codes; enable them to try them on your player.
    _button(SonyBlurayCode.POWER_ON, enabled=False),
    _button(SonyBlurayCode.POWER_OFF, enabled=False),
    _button(SonyBlurayCode.EJECT),
    _button(SonyBlurayCode.PLAY),
    _button(SonyBlurayCode.PAUSE),
    _button(SonyBlurayCode.STOP),
    _button(SonyBlurayCode.REWIND),
    _button(SonyBlurayCode.FAST_FORWARD),
    _button(SonyBlurayCode.PREVIOUS),
    _button(SonyBlurayCode.NEXT),
    _button(SonyBlurayCode.TOP_MENU),
    _button(SonyBlurayCode.POP_UP_MENU),
    _button(SonyBlurayCode.HOME),
    _button(SonyBlurayCode.OPTIONS),
    _button(SonyBlurayCode.RETURN),
    _button(SonyBlurayCode.UP),
    _button(SonyBlurayCode.DOWN),
    _button(SonyBlurayCode.LEFT),
    _button(SonyBlurayCode.RIGHT),
    _button(SonyBlurayCode.OK),
    _button(SonyBlurayCode.DISPLAY),
    _button(SonyBlurayCode.SUBTITLE),
    _button(SonyBlurayCode.AUDIO),
    _button(SonyBlurayCode.RED),
    _button(SonyBlurayCode.GREEN),
    _button(SonyBlurayCode.YELLOW),
    _button(SonyBlurayCode.BLUE),
    _button(SonyBlurayCode.NETFLIX),
    # Only on older remotes.
    _button(SonyBlurayCode.SEN, enabled=False),
    _button(SonyBlurayCode.FAVORITES, enabled=False),
    _button(SonyBlurayCode.NUM_0, enabled=False),
    _button(SonyBlurayCode.NUM_1, enabled=False),
    _button(SonyBlurayCode.NUM_2, enabled=False),
    _button(SonyBlurayCode.NUM_3, enabled=False),
    _button(SonyBlurayCode.NUM_4, enabled=False),
    _button(SonyBlurayCode.NUM_5, enabled=False),
    _button(SonyBlurayCode.NUM_6, enabled=False),
    _button(SonyBlurayCode.NUM_7, enabled=False),
    _button(SonyBlurayCode.NUM_8, enabled=False),
    _button(SonyBlurayCode.NUM_9, enabled=False),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Sony Blu-ray IR buttons from a config entry."""
    if not (infrared_entity_id := entry.data.get(CONF_INFRARED_ENTITY_ID)):
        return
    async_add_entities(
        SonyBlurayIrButton(entry, infrared_entity_id, description)
        for description in BUTTON_DESCRIPTIONS
    )


class SonyBlurayIrButton(
    SonyBlurayIrEntity, InfraredEmitterConsumerEntity, ButtonEntity
):
    """A single remote control key."""

    entity_description: SonyBlurayIrButtonEntityDescription

    def __init__(
        self,
        entry: ConfigEntry,
        infrared_entity_id: str,
        description: SonyBlurayIrButtonEntityDescription,
    ) -> None:
        """Initialize the button."""
        super().__init__(entry, unique_id_suffix=description.key)
        self._infrared_emitter_entity_id = infrared_entity_id
        self.entity_description = description

    @override
    async def async_press(self) -> None:
        """Press the button."""
        await self._send_command(self.entity_description.command_code.to_command())
