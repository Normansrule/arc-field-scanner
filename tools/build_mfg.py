#!/usr/bin/env python3
"""
build_mfg.py — the manufacturing data package, generated from three source files:

  hardware/bom.csv          every part, quantity, specification and where to get it
  hardware/connectors.yml   every header / splice and its pin order
  hardware/connections.csv  every wire, pin by pin (colour, gauge, length)

It checks them against each other AND against the firmware pin map
(firmware/main/pins.h), then writes:

  hardware/harness/arc22_harness.yml + .svg .png .html .tsv   WireViz harness drawing + wire list
  docs/img/harness.svg, docs/img/harness.png                    the same drawing for the website/README
  docs/img/wiring_overview.png, docs/img/breadboard_layout.png  pinout overview + the breadboard hub map
  docs/CONNECTIONS.md                                           pin-by-pin tables, one per module
  docs/BOM.md                                                   the bill of materials as a readable page
  dist/arc-field-scanner-manufacturing-<version>.zip   (with --package)     everything a maker or workshop needs

Run:  python tools/build_mfg.py            (needs: pip install wireviz==0.4.1, apt install graphviz)
      python tools/build_mfg.py --package  (also builds the ZIP)
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile
from collections import defaultdict

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
HW = ROOT / "hardware"
HARNESS = HW / "harness"
DOCS = ROOT / "docs"

# What each firmware pin must reach (part, pin label). Splices/tees are followed through.
EXPECT = {
    "PIN_CAM_SDA": [("CAM", "SDA")], "PIN_CAM_SCL": [("CAM", "SCL")], "PIN_CAM_CS": [("CAM", "CS")],
    "PIN_CAM_MISO": [("CAM", "MISO")], "PIN_CAM_MOSI": [("CAM", "MOSI")], "PIN_CAM_SCLK": [("CAM", "SCK")],
    "PIN_TFT_BL": [("TFT", "LED")], "PIN_TFT_RST": [("TFT", "RESET")], "PIN_TFT_DC": [("TFT", "DC/RS")],
    "PIN_TOUCH_CS": [("TFT", "T_CS")], "PIN_TFT_CS": [("TFT", "CS")],
    "PIN_TFT_MOSI": [("TFT", "SDI(MOSI)"), ("TFT", "T_DIN")], "PIN_TFT_SCLK": [("TFT", "SCK"), ("TFT", "T_CLK")],
    "PIN_TOUCH_MISO": [("TFT", "T_DO")], "PIN_TOUCH_IRQ": [("TFT", "T_IRQ")],
    "PIN_SCAN_BTN": [("SBTN", "A")], "PIN_I2S_BCLK": [("AMP", "BCLK")], "PIN_I2S_LRC": [("AMP", "LRC")],
    "PIN_I2S_DOUT": [("AMP", "DIN")],
}
PULLED_UP = {"PIN_CAM_CS", "PIN_TFT_CS", "PIN_TOUCH_CS"}
COLOUR_NAMES = {"BK": "black", "WH": "white", "GY": "grey", "PK": "pink", "RD": "red", "OG": "orange",
                "YE": "yellow", "GN": "green", "TQ": "turquoise", "LB": "light blue", "BU": "blue",
                "VT": "violet", "BN": "brown", "SN": "resistor leg"}
NICE = {"ESP32": "ESP32-S3", "TFT": "Display", "CAM": "Camera", "CHG": "Charger", "BAT": "Battery (2 × 18650 pack)",
        "BTN": "Power button", "SBTN": "Scan button", "AMP": "Amp", "SPK": "Speaker", "ESP32J3": "ESP32-S3 J3", "RUN": "RUN pigtail", "B5V": "5V splice", "BGND": "GND splice",
        "R1": "R1 10k", "R2": "R2 10k", "R3": "R3 10k", "R4": "R4 4k7", "R5": "R5 4k7"}


def nice(c: str) -> str:
    if c.startswith("BB"):
        return f"Breadboard col {c[2:-1]} {'top' if c.endswith('T') else 'bottom'}"
    return NICE.get(c, c)


def is_bb(c: str) -> bool:
    return c.startswith("BB") and c[2:-1].isdigit()


def repo_url() -> str:
    """https://github.com/<owner>/arc-field-scanner from the git remote (https or an SSH host alias), else Normansrule."""
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.strip()
        m = re.search(r"github[^:/]*[:/]([^/]+)/([^/.]+)", url)
        if m:
            return f"https://github.com/{m.group(1)}/{m.group(2)}"
    except Exception:
        pass
    return "https://github.com/Normansrule/arc-field-scanner"


def load():
    conns = yaml.safe_load((HW / "connectors.yml").read_text())
    wires = list(csv.DictReader((HW / "connections.csv").open()))
    bom = list(csv.DictReader((HW / "bom.csv").open()))
    pins = {m.group(1): int(m.group(2)) for m in
            re.finditer(r"#define\s+(PIN_\w+)\s+(\d+)", (ROOT / "firmware/main/pins.h").read_text())}
    return conns, wires, bom, pins


def nets(conns, wires):
    """Graph of electrical nodes: wires join their two ends; every pin of a `bridge` item (breadboard
    strip, soldered splice) is the same net. Resistors are NOT bridges."""
    adj = defaultdict(set)

    def link(a, b):
        adj[a].add(b)
        adj[b].add(a)

    for w in wires:
        link((w["from"], w["from_pin"]), (w["to"], w["to_pin"]))
    if "ESP32J3" in conns:  # same board: every J3 ground pin is the J1 ground
        for g in ("GND", "GND_21", "GND_22"):
            link(("ESP32J3", g), ("ESP32", "GND"))
    for c, d in conns.items():
        if d.get("bridge"):
            labels = [str(x) for x in d["pinlabels"]]
            for other in labels[1:]:
                link((c, labels[0]), (c, other))

    def reach(start):
        seen, todo = {start}, [start]
        while todo:
            n = todo.pop()
            for m in adj[n]:
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        return seen
    return reach


def check(conns, wires, pins) -> list[str]:
    errs = []
    used = defaultdict(int)
    for w in wires:
        for side in ("from", "to"):
            c, p = w[side], w[f"{side}_pin"]
            if c not in conns:
                errs.append(f"wire {w['wire']}: unknown connector {c}")
            elif p not in [str(x) for x in conns[c]["pinlabels"]]:
                errs.append(f"wire {w['wire']}: {c} has no pin {p}")
            used[(c, p)] += 1
    reach = nets(conns, wires)
    rail3 = reach(("ESP32", "3V3"))
    rail5 = reach(("ESP32", "5V"))
    gnd = reach(("ESP32", "GND"))
    supplies = rail3 | rail5 | gnd
    def gpio_node(gpio):
        hdr = "ESP32" if f"GPIO{gpio}" in [str(x) for x in conns["ESP32"]["pinlabels"]] else "ESP32J3"
        return (hdr, f"GPIO{gpio}")

    for name, gpio in pins.items():
        net = reach(gpio_node(gpio))
        for target in EXPECT.get(name, []):
            if target not in net:
                errs.append(f"{name} = GPIO{gpio} (pins.h) does not reach {target[0]}.{target[1]} in connections.csv")
        if name in PULLED_UP:
            ok = False
            for c, p in net:
                if c.startswith("R") and conns[c].get("value") == "10k":
                    other = "2" if p == "1" else "1"
                    ok = ok or (c, other) in rail3
            if not ok:
                errs.append(f"{name}: no 10 kOhm pull-up from its net to the 3V3 row")
        bad = sorted(net & supplies)
        if bad:
            errs.append(f"{name}: GPIO net touches a supply {bad}")
    for (c, p), n in used.items():
        if (c in ("ESP32", "ESP32J3", "TFT", "CAM", "AMP") or is_bb(c)) and n > 1:
            errs.append(f"{c}.{p} has {n} wires/legs in one pin or hole — use another hole of the same row")
    if any(n[0] in ("B5V", "RUN", "CHG", "BAT") for n in rail3):
        errs.append("3V3 rail is connected to a 5 V / battery net")
    if rail3 & gnd or rail5 & gnd or rail3 & rail5:
        errs.append("supply nets are shorted together")
    # the power path never runs through the breadboard: 5 V has no breadboard strip, and no module
    # ground (ESP32, display, camera, charger) reaches the GND reference strip except via BGND
    if any(is_bb(c) for c, _ in rail5):
        errs.append("5 V reaches a breadboard strip — keep 5 V on the soldered B5V splice")
    if ("AMP", "Vin") not in rail5:
        errs.append("AMP.Vin is not on the 5 V splice")
    for c, p in (("TFT", "GND"), ("CAM", "GND"), ("TFT", "VCC"), ("AMP", "GND"), ("AMP", "Vin")):
        for w in wires:
            if (w["to"], w["to_pin"]) == (c, p) and is_bb(w["from"]):
                errs.append(f"{c}.{p} is fed from the breadboard — use the soldered splice")
    return errs


def harness_yaml(conns, wires) -> dict:
    out = {"metadata": {"title": "ARC Field Scanner harness", "pn": "ARC22-HAR-01",
                        "notes": "Generated from hardware/connections.csv by tools/build_mfg.py — edit the CSV, not this file."},
           "options": {"bgcolor": "WH", "color_mode": "SHORT", "fontname": "arial"},
           "connectors": {}, "cables": {}, "connections": []}
    for name, c in conns.items():
        d = {"type": c["type"], "subtype": c.get("subtype", ""), "pinlabels": [str(x) for x in c["pinlabels"]]}
        if c.get("notes"):
            d["notes"] = c["notes"]
        out["connectors"][name] = d
    groups = defaultdict(list)
    for w in wires:
        groups[w["group"]].append(w)
    titles = {"camera": "Camera bundle (Dupont 26 AWG)", "display": "Display + touch bundle (Dupont 26 AWG)",
              "breadboard": "Breadboard hub: 3V3 row, link, pull-up resistor legs, GND reference",
              "esp32": "ESP32 supply taps", "power": "Power (22 AWG / factory leads)"}
    for g, ws in groups.items():
        cname = f"W_{g}"
        out["cables"][cname] = {"category": "bundle", "colors": [w["colour"] for w in ws],
                                "notes": titles.get(g, g)}
        for k, w in enumerate(ws, 1):
            fi = [str(x) for x in conns[w["from"]]["pinlabels"]].index(w["from_pin"]) + 1
            ti = [str(x) for x in conns[w["to"]]["pinlabels"]].index(w["to_pin"]) + 1
            out["connections"].append([{w["from"]: [fi]}, {cname: [k]}, {w["to"]: [ti]}])
    return out


def render(doc: dict) -> None:
    HARNESS.mkdir(parents=True, exist_ok=True)
    y = HARNESS / "arc22_harness.yml"
    y.write_text("# GENERATED by tools/build_mfg.py from hardware/connections.csv + connectors.yml\n"
                 + yaml.safe_dump(doc, sort_keys=False, width=120))
    if not shutil.which("dot"):
        print("WARNING: Graphviz 'dot' not found (sudo apt install graphviz) — harness drawing not re-rendered")
        return
    exe = shutil.which("wireviz")
    cmd = [exe] if exe else [sys.executable, "-m", "wireviz.wv_cli"]
    subprocess.run(cmd + ["-f", "hpst", str(y)], check=True, cwd=HARNESS)
    (DOCS / "img").mkdir(exist_ok=True)
    for ext in ("svg", "png"):
        shutil.copy2(HARNESS / f"arc22_harness.{ext}", DOCS / "img" / f"harness.{ext}")


HEX = {"BK": "#222222", "WH": "#9aa5ab", "GY": "#7d8790", "PK": "#e46fb0", "RD": "#d8322b", "OG": "#f08a24",
       "YE": "#d9b400", "GN": "#2e9b4f", "TQ": "#19b5b0", "LB": "#6cb8ea", "BU": "#2265c8", "VT": "#7b3fc4",
       "BN": "#8a5a35"}


def wiring_overview(conns, wires, out: pathlib.Path) -> None:
    """Clean schematic-style pinout: ESP32 header J1 in the middle, camera left, display right,
    supplies as net labels, power path along the bottom. Same data as the harness drawing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    fig, ax = plt.subplots(figsize=(15, 10.6))
    ax.set_xlim(0, 150)
    ax.set_ylim(-34, 100)
    ax.axis("off")
    ink, sub = "#17303d", "#4c6470"
    RH = 3.6  # row height

    def box(x, y_top, w, title, sub_t, labels, side):
        h = RH * len(labels) + 8
        ax.add_patch(FancyBboxPatch((x, y_top - h), w, h, boxstyle="round,pad=0.4,rounding_size=1.6",
                                    fc="#f7fafb", ec=ink, lw=1.6))
        ax.text(x + w / 2, y_top - 2.6, title, ha="center", va="center", fontsize=12.5, weight="bold", color=ink)
        ax.text(x + w / 2, y_top - 5.6, sub_t, ha="center", va="center", fontsize=8.2, color=sub)
        pos = {}
        for i, lab in enumerate(labels):
            yy = y_top - 9.5 - i * RH
            px = x + w if side == "right" else x
            ax.plot([px], [yy], "o", ms=4.2, color=ink, zorder=5)
            ha = "right" if side == "right" else "left"
            ax.text(px + (-1.6 if side == "right" else 1.6), yy, f"{lab}", ha=ha, va="center", fontsize=9.4, color=ink)
            pos[lab] = (px, yy)
        return pos

    esp_labels = conns["ESP32"]["pinlabels"]
    esp_l = box(63, 96, 24, "ESP32-S3", "header J1 · 3.3 V logic", [f"{i + 1}  {p}" for i, p in enumerate(esp_labels)], "left")
    esp_r = {k: (v[0] + 24, v[1]) for k, v in esp_l.items()}
    for k, (xx, yy) in esp_r.items():
        ax.plot([xx], [yy], "o", ms=4.2, color=ink, zorder=5)
    cam = box(6, 86, 26, "Camera", "Arducam Mini OV2640", conns["CAM"]["pinlabels"], "right")
    tft = box(118, 90, 27, "Display + touch", "ST7796S / XPT2046", conns["TFT"]["pinlabels"], "left")

    def esp_pin(label):
        i = esp_labels.index(label)
        return f"{i + 1}  {label}"

    # trace each ESP32 pin through breadboard strips to module pins
    by_node = defaultdict(list)
    for w in wires:
        by_node[(w["from"], w["from_pin"])].append((w["to"], w["to_pin"], w))
        by_node[(w["to"], w["to_pin"])].append((w["from"], w["from_pin"], w))
    reach = nets(conns, wires)
    rail3 = reach(("ESP32", "3V3"))

    def ends(lab):
        net = reach(("ESP32", lab))
        via = any(is_bb(c) for c, _ in net)
        pulled = any(c.startswith("R") and conns[c].get("value") == "10k"
                     and (c, "2" if p == "1" else "1") in rail3 for c, p in net)
        col = by_node[("ESP32", lab)][0][2]["colour"] if by_node[("ESP32", lab)] else "GY"
        return [(c, p, col, pulled, via) for c, p in net if c in ("CAM", "TFT")]

    for lab in esp_labels:
        if not lab.startswith("GPIO"):
            continue
        for c, p, col, pulled, via in ends(lab):
            if c == "CAM":
                (x0, y0), (x1, y1) = esp_l[esp_pin(lab)], cam[p]
            else:
                (x0, y0), (x1, y1) = esp_r[esp_pin(lab)], tft[p]
            xm = (x0 + x1) / 2
            xb, yb = (xm - 4 if x1 < x0 else xm + 4), y0 + (y1 - y0) * 0.15
            ax.plot([x0, xb, x1], [y0, yb, y1], color=HEX.get(col, "#555"), lw=2.4, solid_capstyle="round", zorder=3,
                    ls=(0, (5, 1.6)) if via else "-")
            if pulled:
                mx, my = xb + 0.8 * (x1 - xb), yb + 0.8 * (y1 - yb)
                ax.plot([mx], [my], "o", ms=8, mfc=HEX["OG"], mec="white", mew=1.5, zorder=6)

    # supply net labels
    def flag(pt, text, colour, side):
        x, y = pt
        dx = -9 if side == "left" else 9
        ax.plot([x, x + dx * 0.55], [y, y], color=colour, lw=2.4)
        ax.text(x + dx * 0.6, y, text, ha="right" if side == "left" else "left", va="center", fontsize=9,
                weight="bold", color="white", bbox=dict(boxstyle="round,pad=0.25", fc=colour, ec="none"))

    for pin, text, colour in (("VCC", "3V3*", HEX["OG"]), ("GND", "GND", HEX["BK"])):
        x, y = cam[pin]
        ax.text(x - 12, y, text, ha="right", va="center", fontsize=9, weight="bold", color="white",
                bbox=dict(boxstyle="round,pad=0.25", fc=colour, ec="none"))
    flag(tft["VCC"], "5V*", HEX["RD"], "left")
    flag(tft["GND"], "GND", HEX["BK"], "left")
    flag(esp_r[esp_pin("5V")], "5V", HEX["RD"], "right")
    flag(esp_r[esp_pin("GND")], "GND", HEX["BK"], "right")
    flag(esp_l["1  3V3"], "3V3 out", HEX["OG"], "left")
    ax.plot([7.2], [40.5], "o", ms=8, mfc=HEX["OG"], mec="white", mew=1.5)
    ax.text(9, 40.5, "10 kΩ pull-up to 3V3, plugged into the breadboard hub", fontsize=8.6, color=sub, va="center")
    ax.plot([5, 9.5], [44, 44], color=sub, lw=2.2, ls=(0, (5, 1.6)))
    ax.text(11, 44, "dashed = via the breadboard hub (see breadboard_layout.png)", fontsize=8.6, color=sub, va="center")
    ax.text(6, 37, "* camera VCC: 3V3 row of the breadboard, or 5 V only if your board has a regulator\n"
            "* display VCC: 5 V only if verified, else 3V3\n"
            "Not connected: display SDO(MISO), SD pins; J1 RST, GPIO3, GPIO46\n"
            "Header J3: GPIO1 → scan button → GND; GPIO40/41/42 → amp BCLK/LRC/DIN (see CONNECTIONS.md)",
            fontsize=8.6, color=sub, va="top")

    # power path along the bottom
    y = -16
    chain = [("Battery", "1S 4400 mAh\nprotected", HEX["BK"]), ("Charger #6106", "bq25185 + 5 V boost\ncharge via ITS USB-C", HEX["BK"]),
             ("RUN pigtail", "2-pin, removable\nunplug to program", HEX["RD"]), ("5 V splice", "→ ESP32 5V\n→ display VCC*", HEX["RD"])]
    xs = [8, 44, 80, 114]
    for (t, st, _), x in zip(chain, xs):
        ax.add_patch(FancyBboxPatch((x, y - 6), 28, 12, boxstyle="round,pad=0.4,rounding_size=1.6", fc="#eef6fb",
                                    ec=ink, lw=1.4))
        ax.text(x + 14, y + 2.4, t, ha="center", fontsize=11, weight="bold", color=ink)
        ax.text(x + 14, y - 2.6, st, ha="center", va="center", fontsize=8, color=sub)
    for a, b, lab in ((xs[0] + 28.8, xs[1] - 0.8, "JST-PH"), (xs[1] + 28.8, xs[2] - 0.8, "5V+ / 5V−  22 AWG"),
                      (xs[2] + 28.8, xs[3] - 0.8, "22 AWG")):
        ax.annotate("", (b, y), (a, y), arrowprops=dict(arrowstyle="-|>", lw=2.2, color=HEX["RD"]))
        ax.text((a + b) / 2, y + 7.6, lab, ha="center", fontsize=7.6, color=sub)
    ax.add_patch(FancyBboxPatch((44, -33), 28, 7.5, boxstyle="round,pad=0.4,rounding_size=1.6", fc="#fff6e8",
                                ec=ink, lw=1.4))
    ax.text(58, -29.2, "Latching button (C + NC): EN → GND\npushed in = ON · out = OFF", ha="center", va="center", fontsize=8.4, color=ink)
    ax.plot([58, 58], [y - 6.6, -25.3], color=HEX["WH"], lw=2.2)
    ax.text(6, 2, "Power path", fontsize=12.5, weight="bold", color=ink)
    ax.text(150, -33, "ARC Field Scanner · generated from hardware/connections.csv · verify every label on your own boards",
            ha="right", fontsize=7.5, color=sub)
    fig.savefig(out, dpi=130, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def breadboard_layout(conns, wires, out: pathlib.Path) -> None:
    """Map of the SYB-170 hub: every used hole with its wire number, every row's net, the resistors."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Rectangle

    ink, sub = "#17303d", "#4c6470"
    rows = "abcdefghij"
    fig = plt.figure(figsize=(15, 9.2))
    ax = fig.add_axes([0.02, 0.07, 0.56, 0.84])
    ax.set_xlim(-2.2, 19.2)
    ax.set_ylim(-3.6, 15.2)
    ax.set_aspect("equal")
    ax.axis("off")

    def xy(hole):
        r, col = hole[0], int(hole[1:])
        i = rows.index(r)
        return col, 11 - i - (1 if i >= 5 else 0)  # a at the top, channel between e and f

    ax.add_patch(FancyBboxPatch((0.2, -0.6), 17.6, 12.2, boxstyle="round,pad=0.2,rounding_size=0.5",
                                fc="#f3f1ea", ec=ink, lw=1.6))
    ax.add_patch(Rectangle((0.3, 5.75), 17.4, 0.5, fc="#d6d2c4", ec="none"))
    netcol = {"3V3": HEX["OG"], "GND": HEX["BK"]}
    for name, c in conns.items():
        if not is_bb(name):
            continue
        holes = [str(x) for x in c["pinlabels"]]
        (x0, y0), (_, y1) = xy(holes[0]), xy(holes[-1])
        label = c["subtype"].split(" row")[0].split(" for")[0].replace("GND reference", "GND ref")
        fc = netcol.get(label.split()[0], "#1a9fdb")
        ax.add_patch(FancyBboxPatch((x0 - 0.42, min(y0, y1) - 0.42), 0.84, abs(y1 - y0) + 0.84,
                                    boxstyle="round,pad=0.02,rounding_size=0.35", fc=fc, alpha=0.18, ec=fc, lw=1.2))
        top = name.endswith("T")
        ax.text(x0, (max(y0, y1) + 1.05) if top else (min(y0, y1) - 1.05), label, ha="center",
                va="bottom" if top else "top", fontsize=8.5, weight="bold", color=fc, rotation=90)
    for col in range(1, 18):
        for r in rows:
            x, y = xy(f"{r}{col}")
            ax.add_patch(Rectangle((x - 0.13, y - 0.13), 0.26, 0.26, fc="#5d5a52", ec="none"))
    for col in range(1, 18, 2):
        ax.text(col, 11.5, str(col), ha="center", va="center", fontsize=7.5, color=sub, zorder=6)
    for i, r in enumerate(rows):
        x, y = xy(f"{r}1")
        ax.text(-0.35, y, r, ha="center", va="center", fontsize=8, color=sub)
    legend = []
    res_ends = defaultdict(dict)
    for w in wires:
        for side, other in (("from", "to"), ("to", "from")):
            c, p = w[side], w[f"{side}_pin"]
            if not is_bb(c):
                continue
            if w[other].startswith("R") and w["awg"] == "leg":
                res_ends[w[other]][w[f"{other}_pin"]] = p
                continue
            x, y = xy(p)
            ax.plot([x], [y], "o", ms=13, mfc=HEX.get(w["colour"], "#777"), mec="white", mew=1.4, zorder=5)
            ax.text(x, y, w["wire"], ha="center", va="center", fontsize=6.5, weight="bold",
                    color="white" if w["colour"] not in ("YE", "WH", "OG", "LB") else ink, zorder=6)
            dest = f"{nice(w[other])} {w[other + '_pin']}"
            legend.append((int(w["wire"]), p, dest, w["signal"], w["colour"], w["note"]))
    for r, legs in sorted(res_ends.items()):
        (xa, ya), (xb, yb) = xy(legs["1"]), xy(legs["2"])
        opt = "OPTIONAL" in conns[r]["type"]
        ax.plot([xa, xb], [ya, yb], color="#b07a2a", lw=3.2, ls=(0, (3, 1.5)) if opt else "-", zorder=4,
                solid_capstyle="round")
        for (xx, yy) in ((xa, ya), (xb, yb)):
            ax.plot([xx], [yy], "o", ms=6, mfc="#c9c9c9", mec="#6d6d6d", zorder=5)
        ax.text(xa + 0.62 * (xb - xa), ya + 0.62 * (yb - ya), f"{r} {conns[r]['value']}" + (" opt." if opt else ""),
                ha="center", va="center", fontsize=7.4, color="#7a4f12", weight="bold", zorder=7,
                bbox=dict(boxstyle="round,pad=0.15", fc="#f3f1ea", ec="none", alpha=0.92))
    fig.text(0.02, 0.965, "Breadboard hub (SYB-170) — seen from the open seam", fontsize=14, weight="bold", color=ink)
    fig.text(0.02, 0.03, "Column 1 is at the rear (power-button end), row a at the top (display side). "
             "Free strips are yours to experiment with.", fontsize=8.8, color=sub)
    lx = fig.add_axes([0.6, 0.04, 0.39, 0.9])
    lx.axis("off")
    lx.text(0, 1.0, "Hole → goes to", fontsize=12.5, weight="bold", color=ink, va="top")
    for i, (num, hole, dest, sig, col, note) in enumerate(sorted(legend)):
        yy = 0.94 - i * 0.034
        lx.plot([0.01], [yy], "o", ms=11, mfc=HEX.get(col, "#777"), mec="white", transform=lx.transAxes)
        lx.text(0.01, yy, str(num), ha="center", va="center", fontsize=6.3, weight="bold", transform=lx.transAxes,
                color="white" if col not in ("YE", "WH", "OG", "LB") else ink)
        lx.text(0.05, yy, f"{hole:>4}", fontsize=9.5, family="monospace", va="center", color=ink, transform=lx.transAxes)
        lx.text(0.16, yy, f"{dest}  ·  {sig}", fontsize=9.2, va="center", color=ink, transform=lx.transAxes)
    yy = 0.94 - len(legend) * 0.034 - 0.02
    lx.text(0, yy, "Rules", fontsize=11, weight="bold", color=ink, va="top", transform=lx.transAxes)
    rules = ["Low current only: 3V3, logic, pull-ups, I2C.",
             "5 V and module grounds stay on the soldered splices.",
             "Never feed 3V3 from anywhere but the ESP32 3V3 pin.",
             "Resistor legs: bend to length, keep them flat on the board.",
             "GND ref (col 17) is for your own sensors only."]
    for k, t in enumerate(rules):
        lx.text(0.0, yy - 0.045 - k * 0.032, "• " + t, fontsize=9.2, color=sub, va="top", transform=lx.transAxes)
    fig.savefig(out, dpi=130, facecolor="white")
    plt.close(fig)


def connections_md(conns, wires) -> str:
    by = defaultdict(list)
    for w in wires:
        by[w["group"]].append(w)
    L = ["# Pin-by-pin connections", "",
         f"Generated from [`hardware/connections.csv`]({repo_url()}/blob/main/hardware/connections.csv) "
         "by `tools/build_mfg.py`, and checked against the firmware pin map (`firmware/main/pins.h`). "
         "Every ESP32-S3 GPIO is **3.3 V logic**. Verify each header label on your own boards first.", "",
         "![Wiring at a glance](img/wiring_overview.png)", "",
         "Full harness drawing (every wire, splice and colour): [SVG](img/harness.svg) · [PNG](img/harness.png)", "",
         "**Breadboard hub.** Low-current nets meet on a mini breadboard on the left head wall: the 3V3 row "
         "(fed only by the ESP32 3V3 pin), the shared display/touch MOSI and SCK rows, the three chip-select "
         "rows with their 10 kΩ pull-ups, and the camera I2C rows. A breadboard column strip joins five holes, "
         "so one ESP32 pin can reach two module pins without soldering. **5 V and every module ground stay on "
         "the soldered, heat-shrunk B5V / BGND splices** — never battery or 5 V current through the breadboard. "
         "See [WIRING.md](WIRING.md) and [SAFETY.md](SAFETY.md) before power.", "",
         "![Breadboard hub map](img/breadboard_layout.png)", ""]
    titles = {"camera": "Camera (Arducam Mini OV2640, 8-pin)", "display": "Display + touch (ST7796S / XPT2046, 14-pin)",
              "breadboard": "Breadboard hub (3V3 row, link, pull-up resistors, GND reference)",
              "esp32": "ESP32-S3 supply taps", "power": "Power path (battery → charger → RUN → 5 V)",
              "audio": "Audio (MAX98357A I2S amp + 28 mm speaker, ESP32 header J3)",
              "scan": "Hold-to-scan button (momentary, ESP32 header J3)"}
    for g, ws in by.items():
        L += [f"## {titles.get(g, g)}", "",
              "| # | From | → To | Signal | Wire | Length | Note |", "|---|---|---|---|---|---|---|"]
        for w in ws:
            col = COLOUR_NAMES.get(w["colour"], w["colour"])
            awg = w["awg"] if w["awg"] == "factory" else f"{w['awg']} AWG"
            ln = "—" if w["length_mm"] in ("", "0") else f"{w['length_mm']} mm"
            wire = col if w["awg"] == "leg" else f"{col}, {awg}"
            L.append(f"| {w['wire']} | {nice(w['from'])} **{w['from_pin']}** | "
                     f"{nice(w['to'])} **{w['to_pin']}** | {w['signal']} | {wire} | {ln} | {w['note']} |")
        L.append("")
    L += ["## Header pin order", "", "| Part | Pin 1 → last |", "|---|---|"]
    for name in ("ESP32", "ESP32J3", "TFT", "CAM", "AMP", "CHG"):
        c = conns[name]
        L.append(f"| {NICE[name]} — {c['type']} | {' · '.join(f'{i}:{p}' for i, p in enumerate(c['pinlabels'], 1))} |")
    unused = [p for p in conns["TFT"]["pinlabels"] if not any(
        (w["to"] == "TFT" and w["to_pin"] == p) for w in wires)]
    L += ["", f"Unconnected on purpose: display **{', '.join(unused)}**; every ESP32 header J3 pin except GPIO1, GPIO40-42 and pin 1 GND; "
          "GPIO19/20 (USB), GPIO0/3/45/46 (boot straps), GPIO26–37 (flash + PSRAM).", ""]
    return "\n".join(L)


def bom_md(bom) -> str:
    L = ["# Bill of materials", "",
         f"Generated from [`hardware/bom.csv`]({repo_url()}/blob/main/hardware/bom.csv) "
         "(open it in any spreadsheet) by `tools/build_mfg.py`. **KEEP** = core part, measure your unit · "
         "**CANDIDATE** = chosen but not yet validated in this build · **OPTIONAL** = only if a check says so. "
         "Buy against the specification, then measure ([MEASUREMENTS.md](MEASUREMENTS.md)).", ""]
    cats = defaultdict(list)
    for r in bom:
        cats[r["category"]].append(r)
    for cat, rows in cats.items():
        L += [f"## {cat}", "", "| ID | Part | Qty | Specification | Where | Status |", "|---|---|---|---|---|---|"]
        for r in rows:
            where = r["where_to_get"]
            if where.startswith("http"):
                where = f"[link]({where})"
            qty = f"{r['qty']} {r['unit']}".strip()
            spec = r["specification"] + (f" — {r['notes']}" if r["notes"] else "")
            L.append(f"| {r['id']} | {r['part']} | {qty} | {spec} | {where} | {r['status']} |")
        L.append("")
    L += ["## Deliberately not in this build",
          "The old 470 µF capacitor, M3 hardware, 8-LED lighting, separate charger + boost boards, a scan trigger, "
          "SD card, light diffuser, custom PCB or AI accelerator.", "",
          "The wire-by-wire cut list (colour, gauge, length) is in [CONNECTIONS.md](CONNECTIONS.md); "
          "WireViz also writes it as `hardware/harness/arc22_harness.tsv`.", ""]
    return "\n".join(L)


def package(version: str) -> pathlib.Path:
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    out = dist / f"arc-field-scanner-manufacturing-{version}.zip"
    files = {
        "print": list((ROOT / "cad/out/print").rglob("*")),
        "step": list((ROOT / "cad/out/step").glob("*.step")),
        "fit_samples": list((ROOT / "cad/out/fit_samples").glob("*")),
        "hardware": [HW / "bom.csv", HW / "connections.csv", HW / "connectors.yml"]
        + list(HARNESS.glob("arc22_harness.*")),
        "docs": [DOCS / f for f in ("BUILD_GUIDE.md", "BOM.md", "CONNECTIONS.md", "WIRING.md", "SAFETY.md",
                                    "PRINTING.md", "MEASUREMENTS.md", "REQUIREMENTS.md", "VALIDATION.md",
                                    "FIRMWARE.md")],
        "docs/img": [DOCS / "img" / f for f in ("harness.png", "wiring_overview.png", "breadboard_layout.png",
                                                "web/arc22_exploded.jpg", "arc22_cutaway_labeled.png",
                                                "web/arc22_breadboard.jpg", "web/arc22_hero.jpg", "web/arc22_plates.jpg")],
        "gltf": list((ROOT / "cad/out/gltf").glob("*.glb")),
        "": [ROOT / f for f in ("LICENSE", "LICENSE-HARDWARE", "LICENSE-DOCS")],
    }
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, paths in files.items():
            for p in paths:
                if p.is_file():
                    rel = (p.relative_to(ROOT / "cad/out/print") if folder == "print"
                           else p.relative_to(DOCS / "img") if folder == "docs/img" else pathlib.Path(p.name))
                    z.write(p, str(pathlib.PurePosixPath("arc-field-scanner-manufacturing", folder, rel)))
        z.writestr("arc-field-scanner-manufacturing/README.md", f"""# ARC Field Scanner manufacturing package {version}

![Inside the LEFT shell](docs/img/arc22_cutaway_labeled.png)

| Step | Open |
|---|---|
| 1. Measure your parts, then print the fit samples | `docs/BUILD_GUIDE.md` (stages 0-1), `docs/MEASUREMENTS.md`, `fit_samples/` |
| 2. Print the two shells, white and blue | `print/3mf/ARC22_LEFT_2COLOR.3mf`, or `print/stl/ARC22_LEFT_WHITE.stl` + `_BLUE` as ONE object; same for RIGHT; `docs/PRINTING.md` |
| 3. Buy the parts | `hardware/bom.csv`, `docs/BOM.md` |
| 4. Make the harness | `hardware/connections.csv` (every wire, colour, gauge, length), `docs/img/breadboard_layout.png` (breadboard hub), `hardware/arc22_harness.svg`, `docs/CONNECTIONS.md` |
| 5. Assemble, commission, flash | `docs/BUILD_GUIDE.md` (stages 3-6), `docs/SAFETY.md`, `docs/FIRMWARE.md` |
| Edit the design | `step/` (any CAD tool) or the CadQuery source in the repository |

![Wiring](docs/img/wiring_overview.png)

Every ESP32-S3 pin is 3.3 V logic. Nothing in this package is physically validated yet:
see `docs/VALIDATION.md` and `docs/REQUIREMENTS.md`.

Hardware CERN-OHL-P-2.0 (LICENSE-HARDWARE), software MIT (LICENSE), documentation CC BY 4.0 (LICENSE-DOCS).
""")
        z.writestr("arc-field-scanner-manufacturing/MANIFEST.json", json.dumps(dict(
            version=version, created=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            note="Print LEFT and RIGHT (white and blue, seam face down), cut the harness from hardware/connections.csv, "
                 "follow docs/BUILD_GUIDE.md. Nothing here is physically validated yet: see docs/VALIDATION.md."),
            indent=2))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", action="store_true", help="also build dist/arc-field-scanner-manufacturing-<version>.zip")
    ap.add_argument("--version", default="dev")
    ap.add_argument("--no-render", action="store_true", help="skip WireViz (checks + markdown only)")
    a = ap.parse_args()
    conns, wires, bom, pins = load()
    errs = check(conns, wires, pins)
    if errs:
        print("Manufacturing data check FAILED:")
        for e in errs:
            print("  -", e)
        return 1
    print(f"checks: {len(wires)} wires, {len(conns)} connectors, {len(pins)} firmware pins — consistent")
    if not a.no_render:
        render(harness_yaml(conns, wires))
        print("harness drawing → hardware/harness/, docs/img/harness.{svg,png}")
    wiring_overview(conns, wires, DOCS / "img" / "wiring_overview.png")
    breadboard_layout(conns, wires, DOCS / "img" / "breadboard_layout.png")
    print("docs/img/wiring_overview.png, docs/img/breadboard_layout.png written")
    (DOCS / "CONNECTIONS.md").write_text(connections_md(conns, wires))
    (DOCS / "BOM.md").write_text(bom_md(bom))
    print("docs/CONNECTIONS.md, docs/BOM.md written")
    if a.package:
        print("package →", package(a.version).relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
