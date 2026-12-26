> [!WARNING]
> **Korean experimental fork — not ready for the default HACS store**
>
> This is an unmerged experimental fork of
> [tastelessjolt/kia_uvo](https://github.com/tastelessjolt/kia_uvo) branch
> `test/korea-live-haos` (PR [Hyundai-Kia-Connect/kia_uvo#1878](https://github.com/Hyundai-Kia-Connect/kia_uvo/pull/1878)).
> Korean support relies on the unofficial MyHyundai/Pleos browser login flow and an
> unmerged `hyundai_kia_connect_api` fork pinned in
> `custom_components/kia_uvo/manifest.json`. It is not affiliated with or supported
> by Hyundai, Kia, or the upstream maintainers, and may break if the app login flow
> or OAuth client changes.
>
> Never commit or publish captured callback URLs, tokens, the vehicle-control PIN,
> or account/vehicle data. Review the code and back up Home Assistant before use.
>
> Changes on top of `test/korea-live-haos`:
> - Added X-Fingerprint signing for the Korean CCI auth endpoints (token exchange,
>   CCS token exchange, token refresh, PIN authorization) using the public
>   upstream `cci_fingerprint.py` scheme. The endpoint started rejecting unsigned
>   requests with HTTP 400 code 9035; the dependency is pinned to the fixed
>   `SdrgonLee/hyundai_kia_connect_api` fork commit `7c8eb29` (based on PR #1309
>   commit `e124863`, package version `4.31.0.post3`). A vendored snapshot is kept
>   under `third_party/` for offline testing/review only. Home Assistant installs
>   the dependency from the tarball URL in `manifest.json`, not from `third_party/`.
> - Tolerate `infolist_v2.do` responses that omit `startYn` on newer Korean
>   vehicles when capability discovery succeeded and GEN2 + remote HVAC metadata
>   are present; an explicit `startYn=N` still blocks remote start.
> - Post-action state refresh uses cached state and keeps entities available if
>   the status endpoint returns a transient HTTP 500. Failed periodic polls keep
>   the last successful vehicle state and availability until the next regular
>   poll succeeds; no immediate retry timer is added. Initial setup failures and
>   authentication failures still follow normal Home Assistant error handling.
>   A native `remote_start_result` sensor reports `kia_uvo.start_climate` status
>   (`대기` / `요청 중` / `성공` / `실패`) with `action`, `success`, `error`,
>   `detail`, and `occurred_at` attributes; API failures include the actual HTTP
>   error message in `error`.
> - API errors include the failing endpoint, HTTP status, and a truncated response
>   body with known tokens, PIN, and account/vehicle identifiers redacted. The
>   latest error is also saved in diagnostics as `last_api_error`.
> - Migrated climate entity properties to HA native temperature properties
>   (`native_temperature_unit`, `native_current_temperature`,
>   `native_target_temperature`) for HA 2026.12+; no deprecation warnings observed.
> - Fixed a UTF-8 test read on Windows (cp949 default encoding).
> - Added climate native-property, auth-signature, and fallback regression tests,
>   HACS brand assets, and local ignore rules.
>
> **Install with HACS (custom repository):**
> 1. Back up Home Assistant and remove any existing official `kia_uvo` install.
> 2. In HACS, open the menu (⋮) → **Custom repositories**.
> 3. Add `https://github.com/SdrgonLee/hyundai-kia-connect-kr` with category
>    **Integration**.
> 4. Install **Kia Uvo / Hyundai Bluelink** from HACS and restart Home Assistant.
>
> This repository has no GitHub releases yet, so HACS tracks its default branch.
> Home Assistant must be able to download the pinned library tarball from GitHub
> during startup. Do not install alongside the official `kia_uvo` integration
> (same domain).
>
> **Manual install:** back up HA, then copy `custom_components/kia_uvo` into your HA
> `config/custom_components/` directory and restart Home Assistant.

<img src="https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=integration%20usage&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.kia_uvo.total">

## Code Maintainers Wanted

I no longer have a Kia or Hyundai so don't maintain this like I used to. Others who are interested in jumping in are welcome to join the project! Even just pull requests are appreciated!

## Intro

A custom integration for Kia Uvo / Hyundai Bluelink. This project uses our underlying python package: https://github.com/Hyundai-Kia-Connect/hyundai_kia_connect_api.

## Installation

### HACS

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Hyundai-Kia-Connect&repository=kia_uvo&category=integration)

1. Install [HACS](https://hacs.xyz/) if you don't have it already
2. Open HACS in Home Assistant
3. Search for "Kia Uvo"
4. Click the download button

### Manual

1. Copy the `custom_components/kia_uvo` directory to your `config/custom_components/` directory
2. Restart Home Assistant

### Configuration

After installation, go to **Settings** → **Devices & Services** → **Integrations** and search for **Kia Uvo**. Configure your vehicle using your username and password. MyHyundai Korea uses the browser login described below instead of storing an account password.

- AU, EU, CA, CH, IN, NZ, BR, KR and US are supported. USA, India, China, Brazil and Korea support is limited.
- Genesis Support hasn't been tested and has just been added for Canada only. Feedback would be appreciated!
- Multiple cars and accounts are supported. To add additional accounts just go through setup a second time.
- Reconfigure flow is available from the integration options (change credentials or set PIN).
- Scan Interval - fetches cached information from servers every 30 minutes. **Configurable**
- Force Refresh Interval - asks your car for the latest data every 4 hours. **Configurable**
- Force Refresh is disabled between 10PM and 6AM by default. **Configurable**
- By default, distance unit is based on HA metric/imperial preference, you need to configure each entity if you would like other units.

#### MyHyundai Korea login

Choose **Korea** and **Hyundai** in the config flow. Home Assistant will show a MyHyundai authorization link. The registered OAuth callback forwards desktop browsers immediately, so capture it with the browser network log:

1. Open the browser developer tools and select **Network**.
2. Enable **Preserve log**, then open the authorization link.
3. On the Hyundai login page, turn on the **Pleos account login** (`Pleos 계정 로그인`) switch at the bottom before entering your Pleos credentials.
4. After the browser reaches the Hyundai website, filter the requests for `oneapp.hyundai.com/redirect`.
5. Copy that request's complete URL and paste it into Home Assistant with your vehicle-control PIN.

Home Assistant stores the renewable token set in the config entry. It does not store the MyHyundai account password. The integration saves rotated refresh credentials after each token refresh. Browser login is only required again if Hyundai expires or revokes those credentials.

## Supported entities

### Sensors

- Odometer, Total Range, EV Range, Fuel Range
- Car Battery Level (12v), EV Battery Level, EV Battery SOH, EV Battery Capacity, EV Battery Remain
- Estimated Charge Duration (current, fast, portable, station)
- EV Target Range (AC/DC charge)
- Air Temperature, Outside Temperature
- Fuel Level
- Total Power Consumed/Regenerated, Power Consumption 30d
- Front/Rear Seat Status and Heater
- Last Service Distance, Next Service Distance
- Engine Type, DTC Count
- Remote Start Result (`remote_start_result`; latest `kia_uvo.start_climate` state and error details)
- EV Charging Power, EV Charging Current
- Geocoded Location (optional, disabled by default)
- Location Last Updated

### EV Diagnostics (CCS2 vehicles)

- EV Battery Pack Voltage
- EV Battery Temperature (min, max, water)
- EV Battery Chiller RPM
- EV Power Consumption (air conditioning, battery cooling, battery heater)
- EV Off-Peak Start/End Time, EV Departure Time (first/second)

### Binary Sensors

- Engine Running, Ignition, Accessory Status
- Defrost, Heated Rear Window, Heated Steering Wheel, Side Mirror Heater
- EV Battery Charging, EV Battery Plugged In, EV Charge Port Open
- EV Battery Winter Mode, EV Battery Precondition Enabled, EV Battery Heating State
- EV V2L/V2X Status
- EV Schedule Charge Enabled, EV Off-Peak Charge Only Enabled
- Door Open/Close (individual doors), Trunk, Hood
- Window Open/Close (individual windows)
- Lock Status (individual doors)
- Tire Pressure Warnings (individual and all)
- Low Fuel Light, Smart Key Battery Warning
- Brake Fluid Warning, Washer Fluid Warning
- Headlamp Status, Turn Signals, Stop Lamps
- Sunroof Open, Sleep Mode
- Transmission Condition

### Switches

- Climate Control
- EV Charging
- EV Schedule Charge Enabled
- EV Off-Peak Charge Only Enabled

### Number Entities

- EV Charge Limits (AC/DC)
- EV V2L Discharge Limit

### Covers

- Individual Window Control (front left, front right, rear left, rear right) — where supported

### Locks

- Door Lock/Unlock

### Climate

- Climate Control (temperature, mode, defrost) _(WIP — pending merge)_

### Buttons

- Force Refresh
- Open/Close Charge Port, Start/Stop Hazard Lights, Start/Stop Valet Mode, Open/Close Windows _(WIP — pending merge)_

### Device Tracker

- Vehicle Location (GPS)

## Supported services

These can be accessed via Developer Tools > Actions, or called from automations.

- `update`: get latest **cached** vehicle data
- `force_update`: ask the vehicle for its latest data — do not overuse!
- `start_climate` / `stop_climate`: start/stop climate control (starts ICE engine in some regions)
- `start_charge` / `stop_charge`: control EV charging
- `set_charge_limits`: set AC/DC charge capacity limits
- `set_charging_current`: set charging current level (100%, 90% or 60%)
- `open_charge_port` / `close_charge_port`: open or close the charge port
- `lock` / `unlock`: lock or unlock the vehicle
- `set_windows`: open/close individual windows (where supported)
- `start_hazard_lights` / `stop_hazard_lights`: hazard lights only
- `start_hazard_lights_and_horn` / `stop_hazard_lights_and_horn`: panic mode
- `schedule_charging_and_climate`: set planned departure schedule
- `start_valet_mode` / `stop_valet_mode`: valet mode
- `set_navigation`: send a destination to the vehicle's navigation system _(WIP — pending merge)_

### Service availability by region

| Service                       | EU  | EU(>2023), NZ, AU | CA  | USA Kia | USA Hyundai | USA Genesis | China | India | Brazil | Korea |
| ----------------------------- | --- | ----------------- | --- | ------- | ----------- | ----------- | ----- | ----- | ------ | ----- |
| Update                        | ✔   | ✔                 | ✔   | ✔       | ✔           | ✔           | ✔     | ✔     | ✔      | ✔     |
| Force Update                  | ✔   | not tested        | ✔   | ✔       |             |             | ✔     | ✔     | ✔      | ✔     |
| Lock / Unlock                 | ✔   | ✔                 | ✔   | ✔       | ✔           | ✔           | ✔     | ✔     | ✖      | ✔     |
| Start / Stop Climate          | ✔   | ✔                 | ✔   | ✔       | ✔           |             | ✔     | ✔     | ✖      | ✔     |
| Start / Stop Charge           | ✔   | ✔                 | ✔   | ✔       | ✔           |             |       |       | ✖      | ✖     |
| Set Charge Limits             | ✔   | ✔                 | ✔   | ✔       | ✔           |             |       |       | ✖      | ✖     |
| Set Charging Current          | ✔   | ✔                 | ✔   | ✔       | ✔           |             |       |       | ✖      | ✖     |
| Open / Close Charge Port      | ✖   | ✔                 | ✖   | ✖       | ✖           | ✖           | ✖     |       | ✖      | ✖     |
| Set Windows                   | ✖   | ✔                 | ✖   | ✖       | ✖           | ✖           | ✖     |       | ✖      | ✖     |
| Start / Stop Hazard Lights    | ✖   | ✔                 | ✖   | ✖       | ✖           | ✖           | ✖     |       | ✖      | ✖     |
| Start / Stop Hazard + Horn    | ✖   | ✔                 | ✖   | ✖       | ✖           | ✖           | ✖     | ✔     | ✖      | ✖     |
| Schedule Charging and Climate | ✖   | ✔                 | ✖   | ✖       | ✖           | ✖           | ✖     |       | ✖      | ✖     |
| Start / Stop Valet Mode       | ✖   | ✔                 | ✖   | ✖       | ✖           | ✖           | ✖     |       | ✖      | ✖     |
| Set Navigation _(WIP)_        |     | ✔                 |     |         |             |             |       |       |        |       |

## Screenshots

![Device Details](https://github.com/Hyundai-Kia-Connect/kia_uvo/blob/master/Device%20Details.PNG?raw=true)
![Configuration](https://github.com/Hyundai-Kia-Connect/kia_uvo/blob/master/Configuration.PNG?raw=true)

## Troubleshooting

If you receive an error while trying to login, please go through these steps:

1. This integration supports USA, EU, China, India, Australia, New Zealand, Canada, Brazil and Korea. If you are outside these regions, you are welcome to create an issue and become a test user. USA, Brazil and Korea coverage is limited.
2. You can enable logging for this integration specifically and share your logs for investigation. To enable logging, click "Enable debug logging" on the integration. It can be accessed via **Settings → System → Logs**. See [Home Assistant troubleshooting: enabling debug logging](https://www.home-assistant.io/docs/configuration/troubleshooting/#enabling-debug-logging) for details.
3. You can download a redacted diagnostics snapshot to attach to a bug report. Go to **Settings → Devices & Services → kia_uvo**, open the integration entry, click the menu (⋮) and select **Download diagnostics**. The dump is auto-redacted (tokens, device id, PIN, GPS coordinates, and reverse-geocoded addresses are removed) — safe to share. It contains the parsed vehicle state, API class, and version info, which helps diagnose field-mapping and region-specific issues.
