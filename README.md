# Sony Blu-ray IR for Home Assistant

A Home Assistant custom integration that controls **Sony Blu-ray players**
(BDP-S, BDP-BX, UBP-X and similar) over infrared. It is built the same way
as Home Assistant's
[`lg_infrared`](https://github.com/home-assistant/core/tree/dev/homeassistant/components/lg_infrared)
integration and is a sibling of
[ha-sony-bravia-ir](https://github.com/googanhiem/ha-sony-bravia-ir) and
[ha-sony-receiver-ir](https://github.com/googanhiem/ha-sony-receiver-ir). It
sends commands through any entity from Home Assistant's `infrared`
integration, for example an ESPHome device with an IR LED. It can also listen
to the original Sony remote through an infrared receiver.

> [!IMPORTANT]
> **Tested models:** the codes were captured from the remote of the
> **Sony UBP-X700**, and match the irdb and Flipper-IRDB captures of Sony
> Blu-ray players back to 2009. Other models share the same command set and
> should work, but they are untested. Reports from other models, working or
> not, are welcome as issues.

## Requirements

- Home Assistant **2026.8** or newer. It needs the `infrared` integration
  and its emitter/receiver helpers.
- At least one `infrared` emitter entity (to control the player) and/or
  receiver entity (to react to the physical remote), e.g. from ESPHome.

## Installation

<!-- ha-marketplace:exclude-start -->
Click to open the integration in your Home Assistant's **Marketplace**
(*Settings → Marketplace*, Home Assistant 2026.11 or newer), then select
**Install** and restart Home Assistant:

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=googanhiem&repository=ha-sony-bluray-ir&category=integration)

Until the integration is listed in the Marketplace catalog, Home Assistant
first asks to add this repository as a custom repository; confirm and it
opens it.

On Home Assistant 2026.8 to 2026.10, use HACS instead:
[open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=googanhiem&repository=ha-sony-bluray-ir&category=integration),
or add `https://github.com/googanhiem/ha-sony-bluray-ir` under *HACS → ⋮ → Custom
repositories* with category **Integration**.

After the restart, set it up:

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=sony_bluray_ir)

### Manual

Copy `custom_components/sony_bluray_ir` into your Home Assistant
`config/custom_components/` folder and restart.
<!-- ha-marketplace:exclude-end -->

## Setup

*Settings → Devices & services → Add integration → Sony Blu-ray IR*, then choose:

| Field | Meaning |
| --- | --- |
| **Model** | Optional, e.g. `UBP-X700`. Only used to name the device. |
| **Infrared emitter** | Used to send commands. Needed for the media player and buttons. |
| **Infrared receiver** | Optional. Turns presses on the original remote into events, and keeps the media player in step with the remote. |

At least one emitter or receiver is required. You can change all of these
later with *Reconfigure*.

### Following the physical remote

With a receiver set up, *Settings → Devices & services → Sony Blu-ray IR →
Configure* has **Track physical remote**. It's on by default. The device's
included remote control will update the state in Home Assistant. Note:
sometimes button presses may be missed, causing the device to go out of
sync.

When it's on, the media player follows the original remote:

- **Power** flips the power state.
- **Play** sets *Playing*. **Pause** switches between *Playing* and
  *Paused*, as it does on the player.
- **Stop** and **Eject** set *Idle*.
- While the player is off, only Power changes the state.

The `event` entity keeps firing either way. Turn the option off if you only
want Home Assistant's own commands to change the state.

### Update state

**Update state** is on by default, on the same *Configure* screen. Turn it
off if Home Assistant can't keep track of the player's state accurately: it
will just send IR commands and not update the state of the device. The media
player then shows no state (*Unknown*); every action just sends its command,
like pressing a button on the remote. Nothing is remembered across restarts.

While Update state is off, **Track physical remote** is greyed out and has
no effect; its setting is kept and applies again when you turn Update state
back on. Home Assistant forms can't change while you're filling them in, so
the greying out shows the next time you open *Configure*. The `event` entity
and the buttons work the same either way.

## What you get

All entities belong to one device, **Sony Blu-ray Player**.

| Platform | Entity | Needs |
| --- | --- | --- |
| `media_player` | `media_player.sony_blu_ray_player`: on/off, play, pause, stop, next/previous chapter | emitter |
| `button` | One button per remote key (41 in total; see the table below) | emitter |
| `event` | `event.sony_blu_ray_player_received_command`: fires with the key name when the original remote is used | receiver |
| action | `sony_bluray_ir.send_sirc`: send any SIRC code | emitter |

### Limits of infrared

- IR only sends, so the integration never reads anything from the player.
  Power and playback state are *assumed* from the last command Home
  Assistant sent, or the last key the receiver picked up from the original
  remote (see [Following the physical remote](#following-the-physical-remote)),
  and are restored after a restart. Turning off [Update state](#update-state)
  stops this. They can drift if the player misses a key, a disc ends, or the
  player is switched some other way, like HDMI-CEC.
- **Power is a toggle.** Turning the media player on or off sends the Power
  key only when the assumed state says it is needed, so turning on a player
  Home Assistant thinks is on sends nothing. If the state has drifted, use the
  **Power** button. With Update state off, on and off always send Power.
- **Pause is a toggle** on Sony players (a second press resumes), so pausing
  a player that is already *Paused* sends nothing.
- There is no volume: the volume keys on Sony Blu-ray remotes control the TV.

### Discrete power on/off: needs testing

> [!WARNING]
> The **Power on** (`0x2E`) and **Power off** (`0x2F`) buttons **require
> testing**. They follow the numbering Sony uses for discrete power on its TVs
> and receivers, but no capture confirms them for Blu-ray players, so they may
> do nothing on yours.

Try them with the player on and off, and please
[open an issue](https://github.com/googanhiem/ha-sony-bluray-ir/issues) saying
whether they work and on which model. Until they are confirmed, the media
player's turn on and turn off use the **Power** toggle, which is confirmed.

### Sending a key that has no button

1. With a receiver set up, press the key on the original remote and look at
   `event.sony_blu_ray_player_received_command`. Its attributes show
   `address`, `address_bits` and `command`. Unmapped keys on the Blu-ray
   address appear as event type `unknown`.
2. Send it from a script or automation:

```yaml
action: sony_bluray_ir.send_sirc
target:
  entity_id: media_player.sony_blu_ray_player
data:
  address: 7258     # 0x1C5A
  address_bits: 13  # 20-bit SIRC
  command: 83       # 0x53
```

Keys seen on some remotes but not confirmed well enough to have a button
include Slow/Step (`0x53`/`0x54`), Time (`0x28`), Angle (`0x65`), Replay
(`0x76`) and Advance (`0x75`). Please open an issue with the codes you
capture so they can be added.

## How the codes are sent

Sony Blu-ray players use 20-bit Sony **SIRC** on a single address, `0x1C5A`
(device 26, extended device 226). Each command goes out as **three identical
frames**, because Sony devices ignore a single frame. The encoder uses
`infrared_protocols.commands.sony.SonyCommand`. Decoding of received signals
is built in, so it works with every `infrared-protocols` version Home
Assistant has shipped.

The *Source* column says where each code comes from:

- **HA**: the UBP-X700 remote capture used by Home Assistant's
  [`sony_infrared` Blu-ray support](https://github.com/home-assistant/core/pull/195901)
  (`infrared_protocols.codes.sony.bluray`). The tests check these codes
  against it, including the raw timings of Power.
- **irdb**: the [irdb](https://github.com/probonopd/irdb) database,
  `codes/Sony/Bluray player/26,226.csv`.
- **Flipper**: captures of 14 Sony Blu-ray remotes in
  [Flipper-IRDB](https://github.com/Lucaslhm/Flipper-IRDB) (`Blu-Ray/Sony`).
- **assumed**: Sony's usual code for the key, not confirmed for Blu-ray
  players. See [Discrete power on/off: needs testing](#discrete-power-onoff-needs-testing).

| Button | Enabled by default | Command | Source |
| --- | --- | --- | --- |
| Power | yes | `0x15` | HA + irdb + Flipper |
| Power on | yes | `0x2E` | assumed, **needs testing** |
| Power off | yes | `0x2F` | assumed, **needs testing** |
| Eject | yes | `0x16` | HA + irdb + Flipper |
| Play | yes | `0x1A` | HA + irdb + Flipper |
| Pause | yes | `0x19` | HA + irdb + Flipper |
| Stop | yes | `0x18` | HA + irdb + Flipper |
| Rewind | yes | `0x1B` | HA + irdb + Flipper |
| Fast forward | yes | `0x1C` | HA + irdb + Flipper |
| Previous | yes | `0x57` | HA + irdb + Flipper |
| Next | yes | `0x56` | HA + irdb + Flipper |
| Top menu | yes | `0x2C` | HA + irdb + Flipper |
| Pop up/Menu | yes | `0x29` | HA + irdb + Flipper |
| Home | yes | `0x42` | HA + irdb + Flipper |
| Options | yes | `0x3F` | HA + irdb + Flipper |
| Return | yes | `0x43` | HA + irdb + Flipper |
| Up | yes | `0x39` | HA + irdb + Flipper |
| Down | yes | `0x3A` | HA + irdb + Flipper |
| Left | yes | `0x3B` | HA + irdb + Flipper |
| Right | yes | `0x3C` | HA + irdb + Flipper |
| OK | yes | `0x3D` | HA + irdb + Flipper |
| Display | yes | `0x41` | HA + irdb + Flipper |
| Subtitle | yes | `0x63` | HA + irdb + Flipper |
| Audio | yes | `0x64` | HA + irdb + Flipper |
| Red | yes | `0x67` | HA + irdb + Flipper |
| Green | yes | `0x68` | HA + irdb + Flipper |
| Yellow | yes | `0x69` | HA + irdb + Flipper |
| Blue | yes | `0x66` | HA + irdb + Flipper |
| Netflix | yes | `0x4B` | irdb + Flipper |
| SEN | no | `0x4C` | irdb + Flipper |
| Favorites | no | `0x5E` | Flipper |
| 0 | no | `0x09` | irdb + Flipper |
| 1 | no | `0x00` | irdb + Flipper |
| 2 | no | `0x01` | irdb + Flipper |
| 3 | no | `0x02` | irdb + Flipper |
| 4 | no | `0x03` | irdb + Flipper |
| 5 | no | `0x04` | irdb + Flipper |
| 6 | no | `0x05` | irdb + Flipper |
| 7 | no | `0x06` | irdb + Flipper |
| 8 | no | `0x07` | irdb + Flipper |
| 9 | no | `0x08` | irdb + Flipper |

All codes use address `0x1C5A` with 13 address bits. Disabled buttons can be
enabled from the entity settings.

## Development

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv -r requirements_test.txt
.venv/bin/pytest
```

## Trademarks

Sony and the Sony logo are trademarks of Sony Group Corporation. Blu-ray is
a trademark of the Blu-ray Disc Association. The logo in `brand/` is the Sony
image from the
[Home Assistant brands repository](https://github.com/home-assistant/brands/tree/master/core_brands/sony)
and is only used as this integration's icon on Home Assistant's
integrations page, to identify the devices it controls. This is
an unofficial, community project and is not affiliated with or endorsed by
Sony.

## License

MIT
