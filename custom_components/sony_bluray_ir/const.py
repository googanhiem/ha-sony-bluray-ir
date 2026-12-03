"""Constants for the Sony Blu-ray IR integration."""

from collections.abc import Mapping
from typing import Any

DOMAIN = "sony_bluray_ir"
CONF_INFRARED_ENTITY_ID = "infrared_entity_id"
CONF_INFRARED_RECEIVER_ENTITY_ID = "infrared_receiver_entity_id"
CONF_MODEL = "model"
CONF_TRACK_PHYSICAL_REMOTE = "track_physical_remote"
DEFAULT_TRACK_PHYSICAL_REMOTE = True
# Update state: the media player keeps an assumed power and playback state.
# When off it only sends commands, which also turns off following the
# physical remote.
CONF_UPDATE_STATE = "update_state"
DEFAULT_UPDATE_STATE = True


def update_state_enabled(options: Mapping[str, Any]) -> bool:
    """Return whether the media player keeps state."""
    return bool(options.get(CONF_UPDATE_STATE, DEFAULT_UPDATE_STATE))


# Dispatcher signal for keys received from the remote, formatted with the entry ID.
SIGNAL_RECEIVED_COMMAND = f"{DOMAIN}_received_command_{{}}"

MANUFACTURER = "Sony"
DEVICE_NAME = "Sony Blu-ray Player"
DEFAULT_MODEL = "Blu-ray player"
