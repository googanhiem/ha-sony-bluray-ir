"""Media player platform for the Sony Blu-ray IR integration."""

from typing import override

from homeassistant.components.infrared import InfraredEmitterConsumerEntity
from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_platform
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .codes import SIRC_FRAMES_PER_COMMAND, SonyBlurayCode, SonyRepeatedCommand
from .const import (
    CONF_INFRARED_ENTITY_ID,
    CONF_TRACK_PHYSICAL_REMOTE,
    DEFAULT_TRACK_PHYSICAL_REMOTE,
    DOMAIN,
    SIGNAL_RECEIVED_COMMAND,
    update_state_enabled,
)
from .entity import SonyBlurayIrEntity

try:  # Home Assistant 2026.11+ validates with probatio.
    import probatio as vol
except ImportError:  # pragma: no cover - older Home Assistant releases
    import voluptuous as vol

PARALLEL_UPDATES = 1

SERVICE_SEND_SIRC = "send_sirc"
ATTR_ADDRESS = "address"
ATTR_ADDRESS_BITS = "address_bits"
ATTR_COMMAND = "command"
ATTR_FRAMES = "frames"

SEND_SIRC_SCHEMA = {
    vol.Required(ATTR_ADDRESS): vol.All(vol.Coerce(int), vol.Range(min=0, max=0x1FFF)),
    vol.Required(ATTR_ADDRESS_BITS): vol.All(vol.Coerce(int), vol.In([5, 8, 13])),
    vol.Required(ATTR_COMMAND): vol.All(vol.Coerce(int), vol.Range(min=0, max=0x7F)),
    vol.Optional(ATTR_FRAMES, default=SIRC_FRAMES_PER_COMMAND): vol.All(
        vol.Coerce(int), vol.Range(min=1, max=20)
    ),
}

# Assumed states restored after a restart.
RESTORED_STATES = {
    MediaPlayerState.OFF,
    MediaPlayerState.ON,
    MediaPlayerState.IDLE,
    MediaPlayerState.PLAYING,
    MediaPlayerState.PAUSED,
}

# Remote keys that end playback.
STOPPING_EVENT_TYPES = {
    SonyBlurayCode.STOP.name.lower(),
    SonyBlurayCode.EJECT.name.lower(),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Sony Blu-ray IR media player from a config entry."""
    if not (infrared_entity_id := entry.data.get(CONF_INFRARED_ENTITY_ID)):
        return
    async_add_entities([SonyBlurayIrMediaPlayer(entry, infrared_entity_id)])

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_SEND_SIRC, SEND_SIRC_SCHEMA, "async_send_sirc"
    )


class SonyBlurayIrMediaPlayer(
    SonyBlurayIrEntity,
    InfraredEmitterConsumerEntity,
    MediaPlayerEntity,
    RestoreEntity,
):
    """Sony Blu-ray player controlled over infrared.

    Infrared is one-way, so the power and playback state are assumed from the
    last command sent, or the last key received from the remote, and restored
    across restarts. With Update state off there is no state at all: the
    entity only sends commands.

    The player's Power and Pause keys are toggles. With a known state, turning
    on or off and pausing only send the key when it moves the player the
    right way.
    """

    _attr_name = None
    _attr_assumed_state = True
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
    )

    def __init__(self, entry: ConfigEntry, infrared_entity_id: str) -> None:
        """Initialize the media player."""
        super().__init__(entry, unique_id_suffix="media_player")
        self._infrared_emitter_entity_id = infrared_entity_id
        self._attr_state = MediaPlayerState.ON
        self._signal = SIGNAL_RECEIVED_COMMAND.format(entry.entry_id)
        self._stateless = not update_state_enabled(entry.options)
        self._track_physical_remote = not self._stateless and entry.options.get(
            CONF_TRACK_PHYSICAL_REMOTE, DEFAULT_TRACK_PHYSICAL_REMOTE
        )
        if self._stateless:
            self._attr_state = None

    @override
    async def async_added_to_hass(self) -> None:
        """Restore the assumed state and follow keys received from the remote."""
        await super().async_added_to_hass()
        if self._stateless:
            return
        if self._track_physical_remote:
            self.async_on_remove(
                async_dispatcher_connect(
                    self.hass, self._signal, self._async_handle_received_command
                )
            )
        if (last_state := await self.async_get_last_state()) is None:
            return
        if last_state.state in RESTORED_STATES:
            self._attr_state = MediaPlayerState(last_state.state)

    @property
    def _is_off(self) -> bool:
        """Return True if the player is assumed to be off."""
        return self._attr_state == MediaPlayerState.OFF

    @callback
    def _async_handle_received_command(self, event_type: str) -> None:
        """Update the assumed state from a key pressed on the remote."""
        state = self._attr_state
        if event_type == "power_on":
            state = MediaPlayerState.ON
        elif event_type == "power_off":
            state = MediaPlayerState.OFF
        elif event_type == "power":
            state = MediaPlayerState.ON if self._is_off else MediaPlayerState.OFF
        elif self._is_off:
            # Other keys don't wake the player.
            return
        elif event_type == "play":
            state = MediaPlayerState.PLAYING
        elif event_type == "pause":
            if state == MediaPlayerState.PLAYING:
                state = MediaPlayerState.PAUSED
            elif state == MediaPlayerState.PAUSED:
                state = MediaPlayerState.PLAYING
        elif event_type in STOPPING_EVENT_TYPES:
            state = MediaPlayerState.IDLE
        if state == self._attr_state:
            return
        self._attr_state = state
        self.async_write_ha_state()

    @callback
    def _async_set_assumed_state(self, state: MediaPlayerState) -> None:
        """Remember the state a sent command puts the player in, if updating state."""
        if self._stateless:
            return
        self._attr_state = state
        self.async_write_ha_state()

    async def _send(self, code: SonyBlurayCode) -> None:
        """Send a code to the player."""
        await self._send_command(code.to_command())

    @override
    async def async_turn_on(self) -> None:
        """Turn on the player with the Power toggle, unless it is already on."""
        if not self._stateless and not self._is_off:
            return
        await self._send(SonyBlurayCode.POWER)
        self._async_set_assumed_state(MediaPlayerState.ON)

    @override
    async def async_turn_off(self) -> None:
        """Turn off the player with the Power toggle, unless it is already off."""
        if not self._stateless and self._is_off:
            return
        await self._send(SonyBlurayCode.POWER)
        self._async_set_assumed_state(MediaPlayerState.OFF)

    @override
    async def async_media_play(self) -> None:
        """Send play."""
        await self._send(SonyBlurayCode.PLAY)
        self._async_set_assumed_state(MediaPlayerState.PLAYING)

    @override
    async def async_media_pause(self) -> None:
        """Send pause, unless already paused (Pause would resume playback)."""
        if not self._stateless and self._attr_state == MediaPlayerState.PAUSED:
            return
        await self._send(SonyBlurayCode.PAUSE)
        self._async_set_assumed_state(MediaPlayerState.PAUSED)

    @override
    async def async_media_stop(self) -> None:
        """Send stop."""
        await self._send(SonyBlurayCode.STOP)
        self._async_set_assumed_state(MediaPlayerState.IDLE)

    @override
    async def async_media_next_track(self) -> None:
        """Skip to the next chapter or track."""
        await self._send(SonyBlurayCode.NEXT)

    @override
    async def async_media_previous_track(self) -> None:
        """Skip to the previous chapter or track."""
        await self._send(SonyBlurayCode.PREVIOUS)

    async def async_send_sirc(
        self, address: int, address_bits: int, command: int, frames: int
    ) -> None:
        """Send an arbitrary Sony SIRC code."""
        try:
            ir_command = SonyRepeatedCommand(
                address=address,
                address_bits=address_bits,
                command=command,
                frames=frames,
            )
        except ValueError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_sirc",
                translation_placeholders={"error": str(err)},
            ) from err
        await self._send_command(ir_command)
