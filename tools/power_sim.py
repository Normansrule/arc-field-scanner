"""
Power simulation: switch-on current, peak load and battery life of the ARC Field Scanner.

Why: the charger/boost board (Adafruit #6106, bq25185 + 5 V boost) can stall if it is switched on
into more than about 200 mA (docs/SAFETY.md, docs/BOM.md P2). Everything on the 5 V rail is
connected when the button turns the boost on, so the load at that instant decides whether the
scanner starts at all.

Every current below is an ESTIMATE on the 5 V rail, given as (min, typical, max) and drawn from a
triangular distribution. Sources: Espressif ESP32-S3 datasheet current tables (Wi-Fi TX/RX, CPU
modes), the Arducam Mini 2MP Plus listing (normal ~70 mA, low power ~20 mA at 5 V), and typical
4-inch SPI TFT modules (6-8 white backlight LEDs). All are VERIFY: measure your own unit with a USB
meter at Stage 4 of docs/BUILD_GUIDE.md and put the numbers in CURRENTS.

Capacitor inrush (microseconds) is not modelled: the boost's soft start handles that; the risk is
the steady load during soft start, which is what this script adds up.

Writes docs/validation/power_sim.{md,json}.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
VAL = ROOT / "docs" / "validation"
N = 50000
SEED = 22
START_LIMIT = 200.0    # mA the boost may be switched on into (BOM P2, SAFETY.md; VERIFY)
BOOST_LIMIT = 1000.0   # mA continuous boost output (BOM P2)
PACK_WH = 2 * 2.2 * 3.7  # two 18650 cells in parallel, 4400 mAh at 3.7 V nominal (Adafruit #354)
USABLE = (0.85, 0.92)  # share of the pack used before the protection cut-off, by cell age
BOOST_EFF = (0.84, 0.92)

# 5 V rail currents in mA: (min, typical, max). VERIFY every row by measurement.
CURRENTS = {
    "esp_boot":      (40, 60, 90),     # ROM + bootloader + PSRAM init, radio off
    "esp_ui":        (45, 65, 95),     # 240 MHz, drawing the UI, camera polling
    "esp_infer":     (85, 110, 145),   # both cores running the detector, PSRAM busy
    "esp_wifi":      (110, 150, 220),  # station connected, fetching an article (average)
    "esp_wifi_peak": (300, 340, 375),  # TX burst at full power (lasts a few ms)
    "board_misc":    (3, 8, 15),       # power LED, USB-UART chip, LDO quiescent
    "disp_logic":    (3, 6, 12),       # ST7796S + XPT2046
    "backlight":     (50, 75, 120),    # full brightness
    "backlight_dim": (10, 16, 26),     # DIM = PWM 50/255
    "cam_unconfig":  (10, 25, 45),     # sensor powered, not yet set up
    "cam_stream":    (50, 70, 100),
    "cam_idle":      (15, 20, 25),     # low-power mode between scans
    # MAX98357A amp (Adafruit #3006) on the 5 V splice. Datasheet: 2.75 mA quiescent at 5 V,
    # ~0.34 mA standby once the firmware stops BCLK. Output power is capped at -12 dBFS in
    # firmware (about 0.1 W peak into the 8 ohm speaker); class-D efficiency taken as ~80-90 %.
    "amp_unclocked": (0.3, 1.5, 3.4),  # at switch-on: powered, no I2S clock yet
    "amp_standby":   (0.2, 0.34, 0.6), # idle between sounds (BCLK stopped)
    "amp_scan":      (6, 12, 30),      # the scan hum + sonar pings while the button is held
    "amp_chime":     (18, 28, 45),     # a full-level chime at the cap
}

# What is connected and running at the moment the boost switches on.
SWITCH_ON = {
    "Backlight wired straight on (not recommended)": ["esp_boot", "board_misc", "disp_logic", "backlight", "cam_unconfig",
                                                  "amp_unclocked"],
    "Backlight on GPIO6, held off until the camera is set up (default build)": ["esp_boot", "board_misc", "disp_logic", "cam_unconfig",
                                                                "amp_unclocked"],
}

# Worst moment in normal use: a Wi-Fi TX burst while the screen is bright, the camera streams and a
# chime plays (the firmware never sounds during a lookup; counted anyway as a margin).
PEAK = ["esp_wifi_peak", "board_misc", "disp_logic", "backlight", "cam_stream", "amp_chime"]

# Usage profiles: list of (share of time, [loads]).
PROFILES = {
    "Field use: 70 % aiming, 25 % holding the button (scan + sound), 5 % Wi-Fi article lookup": [
        (0.70, ["esp_ui", "board_misc", "disp_logic", "backlight", "cam_stream", "amp_standby"]),
        (0.25, ["esp_infer", "board_misc", "disp_logic", "backlight", "cam_stream", "amp_scan"]),
        (0.05, ["esp_wifi", "board_misc", "disp_logic", "backlight", "cam_idle", "amp_standby"]),
    ],
    "Same, with the screen on DIM": [
        (0.70, ["esp_ui", "board_misc", "disp_logic", "backlight_dim", "cam_stream", "amp_standby"]),
        (0.25, ["esp_infer", "board_misc", "disp_logic", "backlight_dim", "cam_stream", "amp_scan"]),
        (0.05, ["esp_wifi", "board_misc", "disp_logic", "backlight_dim", "cam_idle", "amp_standby"]),
    ],
    "Same as field use, sound muted": [
        (0.70, ["esp_ui", "board_misc", "disp_logic", "backlight", "cam_stream", "amp_standby"]),
        (0.25, ["esp_infer", "board_misc", "disp_logic", "backlight", "cam_stream", "amp_standby"]),
        (0.05, ["esp_wifi", "board_misc", "disp_logic", "backlight", "cam_idle", "amp_standby"]),
    ],
    "Bench: button held non-stop (scanning with sound)": [
        (1.00, ["esp_infer", "board_misc", "disp_logic", "backlight", "cam_stream", "amp_scan"]),
    ],
}


def draw(rng, name):
    lo, mode, hi = CURRENTS[name]
    return rng.triangular(lo, mode, hi, N)


def total(rng, loads):
    return sum(draw(rng, k) for k in loads)


def pct(x, q):
    return round(float(np.percentile(x, q)), 1)


def run() -> dict:
    rng = np.random.default_rng(SEED)
    res = {"switch_on": {}, "peak": {}, "runtime": {}}
    for name, loads in SWITCH_ON.items():
        i = total(rng, loads)
        res["switch_on"][name] = dict(loads=loads, typ=pct(i, 50), p95=pct(i, 95), max=round(float(i.max()), 1),
                                      over_limit_pct=round(float(100 * (i > START_LIMIT).mean()), 2))
    i = total(rng, PEAK)
    res["peak"] = dict(loads=PEAK, typ=pct(i, 50), p99=pct(i, 99), max=round(float(i.max()), 1),
                       over_limit_pct=round(float(100 * (i > BOOST_LIMIT).mean()), 3))
    for name, phases in PROFILES.items():
        avg = sum(share * total(rng, loads) for share, loads in phases)        # mA at 5 V
        p_batt = 5.0 * avg / 1000 / rng.uniform(*BOOST_EFF, N)                  # W from the pack
        hours = PACK_WH * rng.uniform(*USABLE, N) / p_batt
        res["runtime"][name] = dict(avg_ma=pct(avg, 50), hours_p05=pct(hours, 5), hours_typ=pct(hours, 50),
                                    hours_p95=pct(hours, 95))
    write(res)
    return res


def write(res: dict) -> None:
    (VAL / "power_sim.json").write_text(json.dumps(dict(n=N, seed=SEED, start_limit=START_LIMIT,
                                                        boost_limit=BOOST_LIMIT, currents=CURRENTS, **res), indent=2))
    md = ["# Power simulation (auto-generated by `tools/power_sim.py`)", "",
          f"{N:,} draws per case. Every current is an **estimate** on the 5 V rail (see the table at the end); "
          "measure your own unit with a USB meter at Stage 4 of the build guide. Capacitor inrush is not modelled.", "",
          f"## Switch-on load (the boost may stall above about {START_LIMIT:.0f} mA)", "",
          "| Case | Typical | 95th % | Highest drawn | Draws above the limit |", "|---|---|---|---|---|"]
    for name, r in res["switch_on"].items():
        md.append(f"| {name} | {r['typ']:.0f} mA | {r['p95']:.0f} mA | {r['max']:.0f} mA | **{r['over_limit_pct']:.1f} %** |")
    p = res["peak"]
    md += ["", f"## Peak load in use (boost limit {BOOST_LIMIT:.0f} mA)", "",
           f"Wi-Fi transmit burst with the screen bright and the camera streaming: typical {p['typ']:.0f} mA, "
           f"99th percentile {p['p99']:.0f} mA, highest drawn {p['max']:.0f} mA; above the limit in {p['over_limit_pct']:.2f} % of draws.",
           "", f"## Battery life (2 × 18650, {PACK_WH:.1f} Wh nominal)", "",
           "| Use | Average at 5 V | Hours: low (5th %) | typical | high (95th %) |", "|---|---|---|---|---|"]
    for name, r in res["runtime"].items():
        md.append(f"| {name} | {r['avg_ma']:.0f} mA | {r['hours_p05']:.1f} h | **{r['hours_typ']:.1f} h** | {r['hours_p95']:.1f} h |")
    md += ["", "## Estimated currents (5 V rail, mA, VERIFY)", "", "| Load | Min | Typical | Max |", "|---|---|---|---|"]
    for k, (a, b, c) in CURRENTS.items():
        md.append(f"| `{k}` | {a} | {b} | {c} |")
    (VAL / "power_sim.md").write_text("\n".join(md) + "\n")


if __name__ == "__main__":
    r = run()
    print(json.dumps({k: v for k, v in r.items()}, indent=1))
