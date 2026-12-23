# Hold to scan, with sound

The scanner scans **only while you hold the side button**. Press and hold: it takes a photo, runs the detector and plays a scanning hum with sonar pings that rise as the scan goes on. A chime says it found something. Let go and scanning stops at once.

Nothing here has been wired or powered yet (gate G6). This page is the design.

## How it behaves

| You do | It does | You hear |
|---|---|---|
| Switch on | boots, shows the camera view | a short rising chirp |
| **Press and hold** the side button | captures one photo, starts detection on the ESP32-S3 (Wi-Fi off), shows a progress bar and a breathing reticle | a rising power-up sweep, then the scan hum with pings every 0.7 s, pitch rising with progress |
| Keep holding until it finishes | boxes and names appear; it then **scans the next frame** while you keep holding | three rising notes (found) or two falling blips (nothing found) |
| **Release** after a result | keeps the last finished result on screen: tap a box, tap LEARN | a click |
| **Release** before the first result | stops, throws the unfinished scan away, back to aiming | a falling power-down slide |
| Tap MUTE / SOUND (aiming screen) | sound off or on; remembered after a power cycle | |

One scan takes several seconds: Espressif lists about 6.2 s for this model alone on an ESP32-S3, and the full time on this build is **not measured yet**. The progress bar starts from a 7 s guess and then uses the last measured time.

An inference that is already running cannot be cut short (the esp-dl library runs to the end). Releasing the button throws its result away; the next press waits for it to finish first.

## The button

- **Part:** 12 mm **momentary** (self-reset, normally open) panel push button, BOM item P5. It looks like the power button but springs back. Do not use a latching one here.
- **Where:** the left side of the handle, near the top, under the right thumb (`SBTN_X`, `SBTN_Z` in `cad/arc22_params.py`). It works like a push-to-talk key. The front of the handle stays bare, so the scanner never reads as a trigger.
- **Mounting:** it goes in from outside through a 12.5 mm hole; its bezel sits in a 0.6 mm flat seat cut into the rounded handle side; the nut is run down from inside (the CAD keeps room to turn it).
- **Wiring:** ESP32 header J3 GPIO1 → button → J3 pin 1 GND. The firmware turns on the internal pull-up; held = LOW. It is a switch return, not a module ground, so it does not go through the BGND splice.
- **Left-handed?** Not yet: the button is only modelled on the left. A mirrored option needs the right shell to carry it; ask for it.

## The sound hardware

| Part | Choice | Why |
|---|---|---|
| Amplifier | Adafruit #3006, MAX98357A I2S class-D mono, 19.4 × 17.8 × 3.0 mm | digital input (no DAC, no analogue noise from the ESP32), runs from 2.5–5.5 V, takes 3.3 V logic, filterless |
| Speaker | Adafruit #1890 mini metal speaker, 28 mm, 4.5 mm high, 8 Ω, 0.25 W rated (0.5 W max) | small enough for the head wall, loud enough for beeps |

- The **speaker** sits face-down on a 0.8 mm foam gasket behind a grille of 1.6 mm holes in the right head panel, held by a printed ring. The grille is functional; the body stays otherwise plain.
- The **amp** sits on a 2 mm double-sided foam pad on the right head wall, held by four printed corner brackets, header row up, jumpers standing toward the seam.
- Both are in the RIGHT shell. Their three I2S jumpers and two power leads cross the seam: wire them with the shells side by side, then fold the right shell shut like a book.

### Wiring (also in [CONNECTIONS.md](CONNECTIONS.md) and blueprint sheet 3)

| From | To | Wire |
|---|---|---|
| ESP32 J3 GPIO40 | amp BCLK | 26 AWG female-female |
| ESP32 J3 GPIO41 | amp LRC | 26 AWG female-female |
| ESP32 J3 GPIO42 | amp DIN | 26 AWG female-female |
| B5V splice | amp Vin | 24 AWG soldered splice lead, Dupont end |
| BGND splice | amp GND | 24 AWG soldered splice lead, Dupont end |
| amp OUT+ / OUT− | speaker + / − | factory leads into the screw terminal |

GAIN and SD stay unconnected: 9 dB gain, and the board's own pull-up on SD selects the (L+R)/2 mix. The firmware sends the same sample to both channels. SD is **never** wired to a GPIO: on this board it is pulled up to 5 V.

## Speaker safety (why it is not louder)

At 5 V and 9 dB gain the amp can put about 1.7 W into an 8 Ω speaker at full scale, and Adafruit warns that this blows the 0.5 W speaker. The firmware therefore caps every sample at **−12 dBFS**, about 1/16 of full power, roughly 0.1 W worst case. `CONFIG_ARC_AUDIO_VOLUME_PCT` (default 70 %) scales within that cap; menuconfig cannot raise the cap. To go louder, fit a bigger speaker first, then change `AUDIO_CAP` in `firmware/main/audio.cpp`.

When nothing has sounded for about a second, the firmware stops the I2S clock and the amp idles in standby (datasheet: about 0.34 mA). The power simulation counts the amp: about 0.2 h less battery life in field use than with sound muted (estimate, [power_sim.md](validation/power_sim.md)).

## The sounds are code, not files

`firmware/main/audio.cpp` synthesises everything at 22.05 kHz: sine, triangle and square voices with short attack and release ramps (no clicks), a 96 Hz hum with a slow wobble for the scan loop, and decaying pings. Each sound is a few lines in a table (`BOOT`, `SCAN_START`, `FOUND`, ...), so you can retune them without new assets. The web demo plays the same voices through Web Audio.

## Test it (Stage 4, commissioning build)

On the camera page of the commissioning build, hold the side button: the screen shows **SCAN BUTTON: PRESSED** and you hear the scan hum; release and you hear the chime. No sound but the label changes: check the amp's 5 V and the three I2S wires. No label change: check GPIO1 and the button's GND.

## Kconfig

| Option | Default | Meaning |
|---|---|---|
| `ARC_AUDIO_ENABLED` | y | off = silent build (no amp fitted) |
| `ARC_AUDIO_VOLUME_PCT` | 70 | percent of the speaker-safe cap |

Pins are in `firmware/main/pins.h`: `PIN_SCAN_BTN 1`, `PIN_I2S_BCLK 40`, `PIN_I2S_LRC 41`, `PIN_I2S_DOUT 42`. **Verify the J3 pin order on your board's silkscreen** before plugging in.
