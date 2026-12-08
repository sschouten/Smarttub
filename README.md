<div align="center">

# 🛁 Jacuzzi SmartTub

**SmartTub hot tubs (Jacuzzi, Sundance and others) in Home Assistant — an
integration that keeps your tub available, even when the SmartTub cloud is slow.**

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?logo=homeassistantcommunitystore&logoColor=white)](https://hacs.xyz/docs/faq/custom_repositories/)
[![Version](https://img.shields.io/github/manifest-json/v/sschouten/Smarttub?filename=custom_components%2Fjacuzzi_smarttub%2Fmanifest.json&label=version)](https://github.com/sschouten/Smarttub/blob/main/CHANGELOG.md)
[![Validate](https://img.shields.io/github/actions/workflow/status/sschouten/Smarttub/validate.yml?branch=main&label=validate&logo=github)](https://github.com/sschouten/Smarttub/actions/workflows/validate.yml)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.10%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![License](https://img.shields.io/github/license/sschouten/Smarttub)](LICENSE)

[Installation](#-installation) ·
[Features](#-features) ·
[Configuration](#%EF%B8%8F-configuration) ·
[Card](#-smarttub-card) ·
[Entities](#-entities) ·
[Examples](#-examples) ·
[Troubleshooting](#-troubleshooting)

</div>

---

## 🤔 Why?

The SmartTub cloud API (Jacuzzi, Sundance and other SmartTub-connected spas)
regularly needs several seconds per request — sometimes more than 15. When
*status*, *reminders* and *errors* have to arrive together within one short
timeout, one slow request fails the whole update and **every** entity becomes
`unavailable`, even though the status itself arrived.

The result: dashboards full of grey tiles and automations that stop or trigger
on `unavailable`.

This integration is built around that: each request gets its own timeout, the
last good data is kept through short outages, and you can see how the cloud is
doing.

## ✨ Features

| | |
|---|---|
| ⏱️ Status timeout | **30 s**, dedicated |
| 📋 Reminders & errors | Own **20 s** timeout, last known values kept on failure |
| 🛡️ A failed poll | Last good data kept for **5** failed polls in a row |
| 📉 API keeps failing | Poll interval doubles with jitter, up to **10 min** |
| 🎛️ Commands (jets, lights, heater) | **45 s**, unconfirmed commands shown optimistically |
| 🚀 First poll fails at startup | Setup is retried automatically |
| 🔔 Reminder missing at startup | Added as soon as it appears |
| 🪶 Light on the cloud and your database | Reminders every 15 min instead of every poll; no attributes that change with every poll |
| 🩺 Visibility into the API | 5 diagnostic entities, repairs, diagnostics |
| 🔒 Locks, clock and energy | Control locks, spa clock sync, energy sensors in kWh |
| ⚙️ Tuning | All of the above configurable in the UI |
| 🃏 Dashboard | Bundled `custom:smarttub-card` + ready-made dashboards |
| 🌡️ Units | Celsius and Fahrenheit, following Home Assistant |
| 🌍 Translations | English, Dutch |

All values in **bold** are defaults and can be changed in the
[options](#%EF%B8%8F-configuration).

### How a poll works

```mermaid
flowchart LR
    P([Poll]) --> S[fullStatus<br/>30 s]
    P --> R[reminders<br/>20 s]
    P --> E[errors<br/>20 s]
    S -->|ok| OK[Update entities]
    R -->|fails| KR[Keep last reminders] --> OK
    E -->|fails| KE[Keep last errors] --> OK
    S -->|fails| F{Failed polls<br/>in a row &lt; 5?}
    F -->|yes| H[Keep last good data<br/>entities stay available]
    F -->|no| U[Unavailable +<br/>repair issue +<br/>back-off]
    OK --> N[Reset counter,<br/>normal interval]
```

## 📦 Installation

### HACS (recommended)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sschouten&repository=Smarttub&category=integration)

1. Click the button above, or in HACS open **⋮ → Custom repositories** and add
   `https://github.com/sschouten/Smarttub` with type **Integration**.
2. Search for **Jacuzzi SmartTub** and click **Download**.
3. Restart Home Assistant.

### Manual

1. Download this repository and copy `custom_components/jacuzzi_smarttub` to
   `/config/custom_components/jacuzzi_smarttub`.
2. Restart Home Assistant.

### After installing

Go to **Settings → Devices & services → Add integration → Jacuzzi SmartTub**
and log in with your SmartTub app account.

> [!NOTE]
> Use one SmartTub integration per account. Remove any other SmartTub
> integration first, so the cloud is not polled twice.

### Upgrading from 1.x

Version 2 has its own domain (`jacuzzi_smarttub`), and the store cannot update
across a domain change:

1. Remove the old SmartTub entry under **Settings → Devices & services**.
2. Uninstall the old version in HACS / the Marketplace.
3. Install this version and restart Home Assistant.
4. Add **Jacuzzi SmartTub** under **Add integration** and log in.

Entities are created anew. If a new entity ID differs from the old one, rename
it back and the history continues. Actions moved to `jacuzzi_smarttub.*`.

## ⚙️ Configuration

**Settings → Devices & services → Jacuzzi SmartTub → Configure**

| Option | Default | Range | Description |
|---|---|---|---|
| Poll interval | 60 s | 15–900 | Time between polls while the API is healthy |
| Failed polls before unavailable | 5 | 1–30 | Last good data is kept until this many polls in a row failed. `1` = unavailable at the first failed poll |
| Keep the spa clock in sync | off | on/off | Corrects the spa clock when it is 3+ minutes off (at most once an hour) |

The defaults suit almost every spa. Under **Advanced** (collapsed):

| Option | Default | Range | Description |
|---|---|---|---|
| Status timeout | 30 s | 5–120 | Time allowed for `fullStatus`, which drives almost all entities |
| Reminders/errors timeout | 20 s | 5–120 | Time allowed for reminders and errors; on failure the last values are kept |
| Command timeout | 45 s | 5–180 | Time allowed for a command, including the confirmation |
| Maximum poll interval while failing | 600 s | 60–3600 | Upper limit of the back-off; must be at least the poll interval |

Changing options reloads the integration; no restart needed. To change the
email address or password, use **⋮ → Reconfigure** on the integration.

## 🃏 SmartTub card

The integration ships its own dashboard card — no extra download or Lovelace
resource needed. It finds your spa automatically and follows your theme
(light/dark) and language (English/Dutch).

<p align="center">
  <img src="docs/images/card-desktop-dark.png" alt="SmartTub card, full and compact variant, dark theme" width="760"><br>
  <em>Full and compact variant (dark theme)</em>
</p>
<p align="center">
  <img src="docs/images/card-mobile-nl-light.png" alt="SmartTub card on a phone, Dutch, light theme" width="300">
  &nbsp;&nbsp;
  <img src="docs/images/card-cloud-slow.png" alt="SmartTub card while the cloud is slow" width="420"><br>
  <em>Phone layout in Dutch (light theme) · cloud slow: last known data with a warning</em>
</p>

```yaml
type: custom:smarttub-card
```

| Option | Default | Description |
|---|---|---|
| `device_id` | first spa | The spa to show (pick it in the visual editor) |
| `variant` | `full` | `full` or `compact` |
| `name` | spa name | Title of the card |
| `show_filtration` | `true` | Show the filtration block |
| `show_maintenance` | `true` | Show the maintenance reminders |
| `show_circulation` | `false` | Add a tile for the circulation pump |

What you get:

- A top view of your tub: the jets light up when they run, the rim takes the
  colour of the spa lights.
- Water temperature, target temperature with − / + (changes are bundled into
  one command), heating status and heat modes.
- Tiles for jets and lights; tap to toggle, long-press or right-click for
  details.
- Filtration schedule and days until each maintenance task.
- Cloud health: a banner when the cloud is slow and the card shows the last
  known data, poll duration, failed polls and a refresh button.
- Adapts to its width: four tiles side by side on a desktop, two on a phone.

Add it via **Edit dashboard → Add card → SmartTub**, or use one of the
[ready-made dashboards](dashboards/) (built-in cards, Mushroom, or this card;
English and Dutch).

## 🧩 Entities

Each spa gets a thermostat, switches for the jets and pumps, lights, state
sensors and maintenance reminders. On top of those (shown for a spa named
*Jacuzzi J-435*; names follow your spa):

| Entity | Type | What it tells you |
|---|---|---|
| `binary_sensor.<spa>_api_connection` | Connectivity | `on` when the last poll succeeded. Attributes: `holding_last_data`, `consecutive_failures`, `failure_threshold`, `poll_interval`, `last_error` |
| `sensor.<spa>_last_successful_poll` | Timestamp | When data was last received |
| `sensor.<spa>_last_poll_duration` | Duration (s) | How long the last poll took. Attributes per call: `status_duration`, `reminders_duration`, `errors_duration` |
| `sensor.<spa>_consecutive_failed_polls` | Number | Failed polls in a row. Attributes: `total_failures`, `reminders_failures`, `errors_failures`, `last_error` |
| `sensor.<spa>_last_update_from_spa` | Timestamp | When the spa itself last reported to the SmartTub cloud; use it to notice a spa that went offline |
| `sensor.<spa>_water_temperature_measured` | Timestamp | When the water temperature shown was measured |
| `sensor.<spa>_water_care_mode` | Text | Water care mode the spa reports, for example `away_from_home` |
| `button.<spa>_refresh` | Button | Poll the API right now |
| `sensor.<spa>_cellular_signal_strength` / `_quality` | Number | Cellular signal of spas with a cellular link (network and country as attributes) |
| `sensor.<spa>_last_wi_fi_connection` | Timestamp | When the spa was last connected through Wi-Fi |
| `sensor.<spa>_energy_today` / `_energy_yesterday` / `_energy_this_month` | Energy (kWh) | Energy usage as shown in the SmartTub app (estimates based on 240 V, UTC days); *today* and *this month* work in the Energy dashboard |
| `sensor.<spa>_clock_offset` | Duration (min) | How far the spa clock is ahead (+) or behind (−) Home Assistant; the spa clock as attribute |
| `button.<spa>_sync_clock` | Button | Set the spa clock to Home Assistant's time |
| `lock.<spa>_temperature_lock`, `lock.<spa>_spa_lock` | Lock | The spa's control locks (access/maintenance locks are disabled by default) |

These diagnostic entities stay available while polling fails, so you can
always see what is going on.

### Spa clock

The filtration schedule runs on the spa's own clock, which does not follow
daylight saving time. Check `sensor.<spa>_clock_offset`, press
**Sync clock**, enable **Keep the spa clock in sync** in the options, or set
it yourself:

```yaml
action: jacuzzi_smarttub.set_date_time
target:
  entity_id: climate.jacuzzi_j_435_thermostat
data:
  date: "2026-11-03"
  time: "11:30:00"
```

### Energy usage

The energy sensors show the energy usage the SmartTub app shows. The cloud
reports it in 1/22 kWh; the integration converts it to kWh (verified against
the app). Days and months are in UTC, so *today* starts at 01:00 in the
Netherlands in winter.

The action `jacuzzi_smarttub.get_energy_usage` returns the buckets per day (default:
last 7 days) or per month, with `kwh` for each:

```yaml
action: jacuzzi_smarttub.get_energy_usage
target:
  entity_id: climate.jacuzzi_j_435_thermostat
data:
  interval: day
```

### Repairs

| Issue | When |
|---|---|
| **SmartTub cloud API unreachable** | The failure threshold was reached. Clears itself after the next successful poll. |

### Diagnostics

**Settings → Devices & services → Jacuzzi SmartTub → ⋮ → Download diagnostics** includes
the poll statistics and options next to the spa data. E-mail, password, serial
numbers, Wi-Fi name and sensor addresses are redacted.

## 💡 Examples

### Notify when the SmartTub cloud has been unreachable for 15 minutes

```yaml
alias: SmartTub – cloud unreachable
triggers:
  - trigger: state
    entity_id: binary_sensor.jacuzzi_j_435_api_connection
    to: "off"
    for:
      minutes: 15
actions:
  - action: notify.notify
    data:
      title: SmartTub
      message: >
        No data from the SmartTub cloud for 15 minutes
        ({{ state_attr('binary_sensor.jacuzzi_j_435_api_connection', 'last_error') }}).
mode: single
```

### Only act on fresh data

Use the last successful poll in a condition, for example before changing the
temperature based on energy prices:

```yaml
conditions:
  - condition: template
    value_template: >
      {{ now().timestamp()
         - as_timestamp(states('sensor.jacuzzi_j_435_last_successful_poll'), 0)
         < 600 }}
```

### Error notification without false alarms

Trigger on a real change only, not on `unavailable` → `on`:

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.jacuzzi_j_435_error
    from: "off"
    to: "on"
```

## 🔧 Troubleshooting

<details>
<summary><b>Entities still become unavailable</b></summary>

Check `sensor.<spa>_consecutive_failed_polls` and the `last_error` attribute.
If the API is down for longer than *failed polls × poll interval*, entities
become unavailable by design. Raise **Failed polls before unavailable** or the
**Status timeout** if your API is slow but not down.
</details>

<details>
<summary><b>A command shows the new state, but the tub has not changed yet</b></summary>

The SmartTub API accepted the command but did not confirm it within its
confirmation window. The new state is shown optimistically and corrected by the
next poll (at most 3 minutes later). If the command really failed, the next
poll shows the actual state.
</details>

<details>
<summary><b>Debug logging</b></summary>

```yaml
logger:
  logs:
    custom_components.jacuzzi_smarttub: debug
    smarttub: debug
```

Or use **Settings → Devices & services → Jacuzzi SmartTub → ⋮ → Enable debug logging**.
</details>

## 🧪 Development

The tests run inside the Home Assistant core test harness:

```bash
scripts/run_core_tests.sh 2026.10.4
```

Every push is checked by [hassfest](https://developers.home-assistant.io/blog/2020/04/16/hassfest/),
the HACS action and the test suite. See [CONTRIBUTING.md](CONTRIBUTING.md).

## 🙏 Credits

- Based on the SmartTub integration of Home Assistant (Apache License 2.0),
  originally by [@mdz](https://github.com/mdz).
- Uses the [python-smarttub](https://github.com/mdz/python-smarttub) library.

## 📄 License

[Apache License 2.0](LICENSE).

This project is not affiliated with or endorsed by Jacuzzi, SmartTub or Home
Assistant.
