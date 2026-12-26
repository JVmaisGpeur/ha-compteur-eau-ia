# AI Water Meter for Home Assistant

🇫🇷 [Version française](README.md)

**Home Assistant's AI reads your water meter index** from a photo, every 15 minutes (adjustable). No model to train and no pixel-perfect regions to set: a camera pointed at the meter, an adjustable flash, and the AI you already use (Google Gemini, OpenAI, Ollama…).

- Index in m³ ready for the **Energy dashboard** (Water).
- **Plausibility checks**: lower index, impossible rise, unreadable digit → second confirmation photo, then rejection if the error is confirmed.
- **Adjustable flash** (brightness and delay) turned on just before each photo.
- **Setup mode**: live preview with the flash on, brightness adjustable in real time, reading frame around the digits, sharpness / brightness / glare measurements.
- **Rejected photos kept** in Media to understand errors.
- **Bundled ESPHome firmware** for a simple ESP32-CAM camera, or use an existing AI-on-the-edge module.
- French / English.

## Requirements

- Home Assistant **2025.8** or later (AI tasks with attachments).
- An AI integration providing an **AI task** entity able to read images, e.g. **Google Generative AI** (Gemini, free within its quotas). Pick it in the integration or as the default: **Settings → System → General → AI tasks**.
- A photo of the meter: a Home Assistant camera **or** a web address returning a JPEG image.

## Option 1: simple ESPHome camera firmware (recommended)

[`esphome/compteur-eau-esp32cam.yaml`](esphome/compteur-eau-esp32cam.yaml) turns an **AI-Thinker ESP32-CAM** into a simple camera with:

- a camera (1024×768, on-demand image, no continuous stream);
- a **Flash** light dimmable from 0 to 100 % (GPIO4 LED);
- Wi-Fi signal, uptime, Restart button.

1. In the ESPHome add-on: **New device**, paste the file (adapt `name`, and `flip` / `mirror` if the camera is upside down).
2. Set `wifi_ssid`, `wifi_password` and `api_key` in your secrets (see [`secrets.example.yaml`](esphome/secrets.example.yaml)).
3. Flash the ESP32-CAM (first time over USB-serial, then over Wi-Fi) and add it to Home Assistant.

## Option 2: existing AI-on-the-edge module

Keep your firmware: the integration fetches `http://MODULE_IP/capture_with_flashlight` (photo with the module's own flash). Space out or disable the module's own rounds so it answers quickly.

## Installation

1. HACS → ⋮ menu → **Custom repositories** → `https://github.com/JVmaisGpeur/ha-compteur-eau-ia`, category **Integration**.
2. Install **Compteur d'eau IA** and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Compteur d'eau IA**, then:
   - **Photo source**: a Home Assistant camera or a web address;
   - **Flash**: with the ESPHome firmware, pick the "Flash" light;
   - **Reading**: number of black (m³) and red (decimal) digits and, if possible, the **current index** read on the meter.

Everything else has a default value, under **Advanced settings** (collapsed): flash brightness (40 %) and delay (1.5 s), interval (15 min), maximum plausible flow (3 m³/h for a house), confirmation delay, photos kept, hints for the AI. Everything can be changed later under **Configure**.

**Removal**: when you delete a meter from Home Assistant, its entities, data, rejected photos in Media and notification are erased too. Then remove the card from your dashboards.

## Card

The card ships with the integration, nothing else to install: **Edit dashboard → Add card → Compteur d'eau IA**. It finds the meter by itself (pick it in the editor if there are several).

- Always shown: the **index**, today's consumption, the average flow, the time of the last validated reading, a **Read now** button, and the reading **status** with its reason and what to do.
- Blocks to turn on in the editor: **Last photo** (what the AI received) and **Setup mode** (live preview, flash, reading frame, image quality).
- Every block has an "i" button explaining where the figures come from. French or English following the Home Assistant language, light and dark themes.

```yaml
type: custom:compteur-eau-ia-card
show_photo: true
show_setup: true
```

## Setup mode (position, flash, focus)

In the card (**Setup mode** block turned on), or on the device page (**Configuration** section):

1. Turn on **Setup mode**: the flash stays on and the **Preview** camera refreshes every second. Scheduled readings wait; the mode stops by itself after 10 min.
2. **Position**: aim the camera while watching the preview, then adjust the **reading frame** (left, top, width, height in %) around the digits only. The red frame shows on the preview and only this area is sent to the AI.
3. **Flash**: adjust the **flash brightness** live. Aim for **glare** close to 0 % and **brightness** between 35 and 65 %.
4. **Focus**: slowly turn the ESP32-CAM lens and stop when **Sharpness** peaks (relative value: only its variation matters).
5. Turn setup mode off, then **Read now**: the **Last photo** camera shows what the AI received.

## On-demand reading and appliance measurement (washing machine, dishwasher…)

**Read now with result**: `compteur_eau_ia.read` takes a photo, reads the index and returns the result. If a reading is already running, it waits for it and returns its result.

```yaml
action: compteur_eau_ia.read
target:
  entity_id: sensor.water_meter_index
response_variable: reading
# reading["sensor.water_meter_index"] → index, fresh, status, ai_reading, validated_at
```

`fresh` is `true` when a reading made after the request confirmed the index. Otherwise `index` is the last validated index before the request (e.g. rejected photo).

**Measure a cycle**: `measure_start` stores the index at the start, `measure_stop` returns the litres used since.

```yaml
action: compteur_eau_ia.measure_start
target:
  entity_id: sensor.water_meter_index
data:
  name: washing_machine
# … at the end of the cycle
action: compteur_eau_ia.measure_stop
target:
  entity_id: sensor.water_meter_index
data:
  name: washing_machine
response_variable: measure
# measure["sensor.water_meter_index"] → liters, duration_minutes, start_index, end_index, reliable
```

- `reliable` is `true` when both indexes come from readings made at the start and the end.
- The result counts **all the water** through the meter during the cycle (toilet, tap…): an approximation.
- Precision depends on the red digits: 1 L with 3 decimals.
- The `compteur_eau_ia_measure` event carries the same data. Running measurements survive a restart.

## Energy dashboard

**Settings → Dashboards → Energy → Water consumption → Add water source**, then pick **"Water meter – Index"**. You can enter the price per m³ to track the cost.

Do not add "Consumption today" to the Energy dashboard: it is meant for regular dashboards, the Energy dashboard already derives consumption from the index.

## Entities

| Entity | Purpose |
| --- | --- |
| **Index** (m³) | Last validated index. Water, cumulative: for the Energy dashboard. |
| **Consumption today** (L) | Since midnight. |
| **Average flow** (L/h) | Between the last two validated readings. 0 when the index did not move. |
| **Status** | Waiting, Reading, Checking (2nd photo), OK, Unreadable, Rejected: photo too dark, Rejected: index lower, Rejected: rise too high, Error. |
| **Last photo** (camera) | The photo sent to the AI (cropped). |
| **Preview** (camera) | Full image with the reading frame and measurements. |
| Setup mode, flash brightness and delay, reading frame | Live settings (see above). |
| Sharpness, Brightness, Glare | Measurements of the reading area. |
| **Read now** (button) | Starts a reading immediately. |
| Last AI reading, Last validated reading | Diagnostics. |

## How a reading is validated

1. Photo (flash at the chosen brightness; with a Home Assistant camera the first image, often taken before the flash, is discarded), then the AI is asked for the index as text and "readable yes / no". An almost black photo is not sent to the AI: it counts as a doubtful reading ("Rejected: photo too dark" status if the second photo is dark too).
2. Whole m³ only change every 1,000 litres: if the AI reads m³ lower than the last validated index (“0122” instead of “0123”) with the same decimals, the reading **confirms the index** instead of being rejected. The **rollover to the next m³** is recognised even if the AI still reads the old m³ (0123.004 after 0123.998): a rise of 100 L at most, kept after a matching second photo. The AI is also told the m³ of the last validated index. To read digits, prefer a “Flash” model (not “Lite”) with a temperature of 0 in the AI task.
3. The index is **accepted** if it is greater than or equal to the previous one and the rise matches a plausible flow. A drop of at most 3 units of the last digit (and at least 1 litre) is ignored (a wheel between two digits).
4. Otherwise, a **second photo** after the confirmation delay (2 min by default). If it is fine it is kept; if the error is confirmed the reading is **rejected**: the index does not change, both photos are saved under **Media → compteur_eau_ia** with the AI answer, and the `compteur_eau_ia_rejected` event is fired.
5. With no known index, the first index requires **two matching readings**.
6. If the AI reads the same lower index three times in a row, a notification suggests **setting the index**: the stored index may have been wrong.

## Setting the index

```yaml
action: compteur_eau_ia.set_index
target:
  entity_id: sensor.water_meter_index
data:
  value: 1234.567
```

No spike in the Energy dashboard: the index uses the "total" state class, so a decrease is not taken as a meter reset.

## Getting notified of a rejection

```yaml
triggers:
  - trigger: event
    event_type: compteur_eau_ia_rejected
actions:
  - action: notify.notify
    data:
      message: "Water meter: reading rejected ({{ trigger.event.data.reason }}), AI: {{ trigger.event.data.readings }}"
```

`compteur_eau_ia_accepted` (index, previous) is fired for every validated index.

## Tips

- Camera **fixed and perpendicular** to the meter, 8–12 cm away; adjust the ESP32-CAM lens focus if blurry.
- **Glare**: lower the flash brightness or add a diffuser in front of the LED.
- Describe unusual meters in **Extra hints for the AI**, e.g. "The index is on the upper line".
- **Free quota**: one reading every 15 min makes 96 requests a day, and a doubtful reading costs two. Gemini's free tier can be much lower: in late 2026 we observed 20 requests a day with a “Flash” model. Once the quota is used up, readings fail until it resets. To stay within that limit, set the **interval** to 90 min or more (16 readings a day), or switch to the paid tier. Quotas depend on the model and change over time: check yours in Google AI Studio. It is shared with other integrations using the same key and model.

## License

MIT – © 2026 JVmaisGpeur
