# GeekMagic Radar 360 — ESPHome clock

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

`dist/radar360-clock.yaml` turns the GeekMagic Radar 360 (model RD03, stock firmware id `radar21en`) into an analog and digital clock. It has:

- an analog face and four digital faces: Modern, 7-segment LED, 14-segment LED and Flip, with seven colour themes for the analog and Modern faces
- time synced over the internet (SNTP), with a timezone you can pick on the web page
- 24-hour or 12-hour (AM/PM) time, and an optional date in common formats, which you can turn on or off separately for the analog and digital faces
- a second hand you can switch on or off
- a dimmable backlight, with a night mode that has its own brightness and clock style
- a button on the back side

![Clock preview](images/clock-preview@2x.png)

## Hardware

The pin map and panel init sequence come from [scottbambrick/esphome-geekmagic-radar-360](https://github.com/scottbambrick/esphome-geekmagic-radar-360) (MIT licensed). That project worked them out on a real unit. The init sequence was originally ported from xboot via [MaliosDark/Arduino_GC9B72](https://github.com/MaliosDark/Arduino_GC9B72).

| Function | GPIO | Notes |
|---|---|---|
| SPI CLK | 12 | 4-wire SPI, mode 0, 20 MHz |
| SPI MOSI | 11 | write-only, no MISO |
| DC | 13 | |
| RST | 8 | |
| CS | — | tied low on the board; don't set `cs_pin` |
| TE | 15 | panel output; not used here |
| Backlight | 5 | **active LOW**, PWM-dimmable |
| Button | 38 | active low, external pull-up |

- **Panel:** 2.1" round IPS, 360×360, GC9B72-compatible controller.
- **Chip:** ESP32-S3R8 with 8 MB octal PSRAM and 16 MB flash.
- **Not present:** touch and I²C devices.
- **USB-C:** carries power only, so there's no serial flashing or esptool backup.

## Flashing (no cable needed)

> ⚠️ **You can't go back to the stock firmware.** GeekMagic doesn't publish the stock firmware, and you can't back it up over USB. The first upload overwrites both OTA slots. Only flash this if you're happy to keep ESPHome.

1. Set the device up with the stock app or web UI so it joins your Wi-Fi, and note its IP address.
2. Create `dist/secrets.yaml` next to the YAML. You can start from `secrets.template.yaml` in the repo root (`cp secrets.template.yaml dist/secrets.yaml`):

   ```yaml
   wifi_ssid: "YourWiFi"
   wifi_password: "YourPassword"
   api_key: "<32-byte base64 key, e.g. from: openssl rand -base64 32>"
   ota_password: "<choose a password, e.g. from: openssl rand -hex 16>"
   web_username: "admin"
   web_password: "<choose a password>"
   ```

3. Set your default timezone in the `substitutions` at the top of `dist/radar360-clock.yaml`. It's `Europe/Oslo` unless you change it:

   ```yaml
   substitutions:
     timezone: Europe/Oslo   # any full IANA name, e.g. America/New_York
   ```

   You can change the timezone later on the web page, too. See [Timezone](#timezone).

4. Compile, **keeping `name: radar21en`**. The stock updater rejects any image with a different project name.

   ```bash
   esphome compile dist/radar360-clock.yaml
   ```

5. Upload the OTA image through the stock firmware's web updater:

   ```bash
   curl -X POST http://<device-ip>/api/ota -H 'Content-Type: application/octet-stream' --data-binary @dist/.esphome/build/radar21en/build/firmware.ota.bin
   ```

   That is the path ESPHome 2026.11 uses. If it doesn't exist on your version, run `find dist/.esphome -name firmware.ota.bin` to locate the file.

6. The device reboots into ESPHome and appears in Home Assistant. Later updates go over normal ESPHome OTA, which asks for `ota_password`, so you can change `name:` from then on.

## Manual update from a browser

Once ESPHome is running, the clock serves its own web page at `http://<device-ip>/`. It asks for the `web_username` and `web_password` from your `secrets.yaml`.

1. Compile the firmware, or download it from the ESPHome dashboard in **OTA (legacy) format**.
2. Open the page, scroll to **OTA Update**, choose the `.bin` file, and click **Update**.
3. The clock reboots into the new firmware.

Upload the OTA file. The factory ("modern") file has the bootloader in front of the app, and the updater rejects it. If you only have a factory file, convert it first:

```bash
python3 tools/factory2ota.py firmware.factory.bin
```

The same page also shows the brightness, the second-hand switch, the button state and the logs.

## Controls

| Action | Effect |
|---|---|
| Short press | Steps the backlight through 100 % → 40 % → 15 % → 100 % |
| Long press (1–5 s) | Switches between analog and digital view |
| Hold for 10 s | Reboots the clock (the backlight goes off just before it restarts) |
| Web page / Home Assistant | `Clock style` (Analog / Digital), `Digital style` (Modern / 7-segment / 14-segment / Flip), `Color theme`, `Silk top` / `Silk bottom` (Flip texts), `LED color` (Red / Green), `Unlit segment brightness` (0–100 % slider), `Brightness` (0–100 % slider; 0 % turns the backlight off), `Show second hand`, `Inverted view`, `Show date on analog clock`, `Show date on digital clock`, `Time format`, `Date format`, `Timezone region` / `Timezone city`, night mode settings, `Wi-Fi transmit power`, `Button` sensor |

The analog face and the Modern digital face share seven colour themes, chosen with **Color theme**: Graphite (the default), Ocean, Forest, Sunset, Amber, Mono, and the light Paper. On the Modern face the theme sets the dial, rim, seconds ring, time, date and AM/PM colours. On the analog face it sets the dial, rim, ticks, numerals, hands, second hand and date. It doesn't affect the LED and Flip faces.

On the analog face, `Inverted view` (and `Night inverted view` at night) takes priority: when it's on, the face uses the light inverted look, whatever the theme.

![Color themes on the analog face](images/clock-preview-analog-themes.png)

![Color themes on the Modern face](images/clock-preview-themes.png)

The Flip style shows the hours and minutes on two flip cards on a green circuit board. The seconds light up as LEDs around the edge, the date sits in a silkscreen box under the cards, and AM/PM is printed above them.

The white silkscreen texts at the top and bottom of the board are settings: **Silk top** (default `RADAR 360`) and **Silk bottom** (default `FLIP REV A`), up to 12 characters each (longer input is cut to 12). They support ASCII and the Norwegian, Danish and Swedish letters Æ Ø Å Ä Ö (upper and lower case); other characters are skipped. Texts with many wide letters can run past the clear area on the board.

![Flip style](images/clock-preview-flip.png)

The board is one image, `dist/radar360-clock/flip-pcb.png`, made by `tools/gen_flip_background.py`. To change the board, edit the script and run it with ESPHome's own Python, which has Pillow:

```bash
$(brew --prefix esphome)/libexec/bin/python3 tools/gen_flip_background.py
```

The 7- and 14-segment styles use the [DSEG fonts](https://github.com/keshikan/DSEG) by keshikan (SIL Open Font License 1.1, see `dist/radar360-clock/fonts/DSEG-LICENSE.txt`). They always draw on a black face, with faint unlit segments. `Unlit segment brightness` sets how bright those are compared with the lit ones: 0 % hides them, 15 % is the default, and 100 % makes them as bright as the lit segments. `Inverted view` (and `Night inverted view`) affects only the analog face. All digital faces, Modern included, are always drawn dark. ESPHome needs the `radar360-clock/` folder (fonts, timezone tables and the Flip background) next to the YAML to compile. If you build in the ESPHome dashboard, copy everything in `dist/` (the YAML and the `radar360-clock/` folder) into the dashboard's config folder.

### Time and date format

The **Time** group on the web page also sets the formats:

- **Time format:** `24 hour` (default) or `12 hour (AM/PM)`. With 12 h, the digital faces show the hour without a leading zero and a small `AM`/`PM` above the time. The analog face isn't affected.
- **Date format:** `dd.mm.yyyy` (default), `dd/mm/yyyy`, `mm/dd/yyyy`, `yyyy-mm-dd` or `dd-mm-yyyy`. It applies to the date on both the analog and digital faces.

In `dd.mm.yyyy` a leading zero in the day is shown as a space, so 7 December 2026 shows as ` 7.12.2026`. The other formats keep their leading zeros. On the 7- and 14-segment faces the dots in `dd.mm.yyyy` are the digits' decimal points. The other formats use a smaller font so their full-width separators fit, and the 7-segment font has no `/`, so it shows `-` instead.

On the analog face the date sits below the centre, under the hands. Show it with `Show date on analog clock` (off by default) and `Show date on digital clock` (on by default).

![Date on the analog, Modern, 7-segment and 14-segment faces](images/clock-preview-date.png)

![12 h time and other date formats on the Modern, 7-segment and 14-segment faces](images/clock-preview-formats.png)

### Timezone

The **Time** group on the web page picks the timezone with two dropdowns, covering every IANA timezone (597 in tzdata 2026f). Daylight saving time is handled automatically.

- **Timezone region:** Africa, America, Antarctica, Asia, Atlantic, Australia, Europe, Indian, Pacific, or Other. Other holds UTC, `Etc/GMT±n` and older names such as `US/Eastern`.
- **Timezone city:** the cities in that region.

All ~600 names don't fit in one dropdown: the web page receives each setting as one message of at most 5 KB, so the clock swaps the city list whenever the region changes. **After you change the region, reload the page** to see the new region's cities. The clock switches to the region's first city right away, then to the city you pick. Home Assistant also picks up the new city list only when it reconnects to the clock.

A change takes effect at once and survives reboots.

**Default timezone:** `Europe/Oslo`. It's set by the `timezone` substitution at the top of `dist/radar360-clock.yaml`, and it's used until you pick another timezone on the web page:

```yaml
substitutions:
  timezone: Europe/Oslo
```

It must be a full IANA name, such as `Europe/London`, `America/New_York` or `UTC`. If the name isn't recognized, the clock logs a warning and uses UTC. A choice made on the web page always wins over this default, also after a reboot.

The tables come from two generated files in `dist/radar360-clock/`, next to the YAML (copy that folder to the ESPHome dashboard's config folder too):

- `dist/radar360-clock/timezone_regions.yaml` holds the region dropdown options.
- `dist/radar360-clock/timezones.h` holds the DST rules, names and city lists.

To refresh them after a tzdata update, run the generator with ESPHome's own Python:

```bash
$(brew --prefix esphome)/libexec/bin/python3 tools/gen_timezones.py
```

The clock saves your choice as a position in the list, so after regenerating, check the timezone setting once.

### Night mode

Night mode is set up in the **Night mode** group on the web page. The same settings also appear in Home Assistant.

Night mode uses the night brightness and night clock style. Turn it on and off by hand with the **Night mode** switch, or let **Automatic night mode** switch it at the start and end times. The `Night mode` switch always shows the current state, also when the automatic mode changed it.

| Setting | Default | |
|---|---|---|
| Night mode | — | on = night mode now; follows the automatic mode |
| Automatic night mode | on | switches night mode on at the start time and off at the end time |
| Night start | 22:00 | one `hh:mm` time field |
| Night brightness | 10 % | used from the start time |
| Night end | 07:00 | one `hh:mm` time field |
| Day brightness | 100 % | used from the end time |
| Night clock style | Same as day | Analog, Digital modern, Digital 7-segment, Digital 14-segment or Digital flip during the night window |
| Night inverted view | off | replaces `Inverted view` during the night window (analog face only) |

- **Time format:** the time fields use your browser's time picker. They show 24 h when the browser or OS uses a 24 h locale.
- **Midnight:** a window that crosses midnight works (for example 22:30 → 06:45).
- **0 %** turns the backlight off.
- **Clock face at night:** while night mode is on, the clock uses `Night clock style` and `Night inverted view`. Otherwise it uses the normal `Clock style`, `Digital style` and `Inverted view`. If `Night clock style` is anything other than *Same as day*, a long press on the button in night mode changes only the daytime style.
- **Start equal to end** disables the window: automatic night mode then keeps the clock in day mode.
- **Manual night mode:** a change with the `Night mode` switch lasts until the next start or end time, when automatic night mode takes over again. Changing the start or end time, the time zone, or turning `Automatic night mode` on also applies the automatic state right away. Turning `Automatic night mode` off keeps the current mode.
- **Manual brightness:** brightness is applied when night mode turns on or off, and when you change the brightness for the current mode. If you change the brightness by hand (button or the `Brightness` slider), it stays until night mode next turns on or off.
- **After a reboot:** settings and the night mode state survive reboots. With automatic night mode on, the right mode and brightness are applied as soon as the clock has the time. Set your time zone as described in [Timezone](#timezone).

### Wi-Fi transmit power

`Wi-Fi transmit power`, in the Wi-Fi group on the web page, sets how strongly the clock transmits, in 3 dB steps. Each step doubles the power:

| Setting | 2 dBm | 5 dBm | 8 dBm | 11 dBm | 14 dBm | 17 dBm | 20 dBm |
|---|---|---|---|---|---|---|---|
| Power | 2 mW | 3 mW | 6 mW | 13 mW | 25 mW | 50 mW | 100 mW |

The default is 14 dBm (25 mW). Lower power means smaller current spikes when the radio transmits, which can stop the screen from blinking dark on a weak USB supply. Raise it if the clock is far from the router and the connection is unstable. A change applies at once and is kept after a reboot.

The clock can't be reflashed over USB, so a setting too low to reach the router could lock you out. To prevent that, if Wi-Fi stays down for 60 seconds the clock switches to full power (20 dBm) and logs a warning. It stays at full power until the next reboot or until you change the setting again.

## Notes

- A full redraw at 20 MHz takes about 0.1 s, which is fine for a clock that updates once a second. `data_rate: 40MHz` may also work if you want faster redraws.
- **Security:** the Home Assistant API is encrypted with `api_key`. ESPHome OTA uploads need `ota_password`, and the web page (including its firmware upload) needs `web_username` / `web_password` with digest login. ESPHome checks the OTA password, but it doesn't encrypt the firmware image while it's uploaded, and the web page uses plain HTTP, so only update the clock from a network you trust.
- The clock doesn't need Home Assistant. ESPHome normally reboots a device when no Home Assistant client has connected for 15 minutes; that's turned off here (`api: reboot_timeout: 0s`), so the clock keeps running on its own.
- The upstream GC9B72 init ends with `[0x36, 0x00]` (MADCTL). It's left out here, because sending it stops ESPHome's `rotation:` option from working.

## License

This project is released under the [MIT License](LICENSE). The fonts keep their own licenses, which allow using and shipping them with MIT-licensed software:

- **DSEG** by keshikan (7- and 14-segment faces): SIL Open Font License 1.1, included in `dist/radar360-clock/fonts/` with its license (`DSEG-LICENSE.txt`).
- **Oswald** by Vernon Adams (Flip digits) and **Roboto Condensed** by Google (other text): SIL Open Font License 1.1. ESPHome downloads them from Google Fonts at build time, so they aren't stored in this repository.
