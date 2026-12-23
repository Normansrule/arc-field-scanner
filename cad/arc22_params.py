"""
ARC Field Scanner Mk IV "Loop" — every fit dimension in one place.

Shape: one closed, rounded loop. A glowing arc at the back, a pebble-shaped head
with the touchscreen deck on top and the camera in its rounded nose, an upright
handle straight under the nose, and a bottom bar that closes the loop. Nothing
juts forward of the handle, so it reads as a scanner, not a pistol.

Coordinate system (ASSEMBLY coordinates, used by STEP/BREP and all checks):
  X = back-front   (+X toward the camera nose)
  Y = width        (seam plane Y = 0; LEFT shell is Y <= 0, RIGHT shell is Y >= 0)
  Z = height       (the bottom of the loop sits at Z = 4)
Units: millimetres.

Rules
-----
* Every value that depends on YOUR physical parts is listed in MEASURED and
  starts life flagged VERIFY. Measure your unit (docs/MEASUREMENTS.md), put the
  numbers in measurements/my_units.toml, and rebuild. The build prints every
  value that is still unverified.
* Never "fix" a fit by scaling the scanner. Change a named value, relocate a
  part, or reshape a non-critical region.
"""
from __future__ import annotations

import copy
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent
MEAS_FILE = ROOT.parent / "measurements" / "my_units.toml"

# ---------------------------------------------------------------------------
# MEASURED values: (value, source). source "VERIFY" = nominal/reference guess.
# ---------------------------------------------------------------------------
MEASURED: dict[str, tuple[float, str]] = {
    # --- Display: Hosyond 4.0" ST7796S + XPT2046 (MSP4021 reference) -------
    "DISP_PCB_W": (61.74, "VERIFY: MSP4021 drawing and LCDwiki agree (short side, becomes Y)"),
    "DISP_PCB_H": (108.04, "VERIFY: MSP4021 drawing and LCDwiki agree (long side, becomes Z)"),
    "DISP_PCB_T": (1.6, "VERIFY: calipers on bare PCB edge"),
    "DISP_ACTIVE_W": (55.68, "VERIFY: MSP4021 reference active area"),
    "DISP_ACTIVE_H": (83.52, "VERIFY: MSP4021 reference active area"),
    "DISP_ACTIVE_OFF_Z": (4.0, "VERIFY: active-area centre minus PCB centre, +Z = away from header"),
    "DISP_ACTIVE_OFF_Y": (0.0, "VERIFY"),
    "DISP_GLASS_W": (60.48, "VERIFY: MSP4021 drawing, RTP OD 60.48 +/-0.2"),
    "DISP_GLASS_H": (93.87, "VERIFY: MSP4021 drawing, RTP OD 93.87 +/-0.2"),
    "DISP_GLASS_OFF_Z": (2.5, "VERIFY: glass centre minus PCB centre, +Z = away from header"),
    "DISP_GLASS_STACK": (4.05, "VERIFY: MSP4021 drawing, 5.65 total without header minus 1.60 PCB"),
    "DISP_BACK_POP": (4.0, "VERIFY: tallest part on PCB back (SD slot etc.), excluding header"),
    "DISP_HDR_SPACER": (2.5, "VERIFY: header plastic spacer height on PCB back"),
    "DISP_HDR_PINS": (14, "VERIFY: pin count of the display header"),
    "DISP_HDR_INSET": (3.0, "VERIFY: header row centre distance from its PCB edge"),
    "DISP_BARE_SIDE": (5.0, "VERIFY: bare strip width inward from each long PCB edge at the corners"),
    "DISP_BARE_END_HDR": (6.0, "VERIFY: bare PCB length at the header end (front face, beyond glass)"),
    "DISP_BARE_END_FAR": (2.5, "VERIFY: bare PCB length at the far end (front face, beyond glass)"),
    # --- Camera: Arducam Mini / Mini Plus OV2640 2MP SPI ------------------
    "CAM_PCB_W": (24.0, "VERIFY: Arducam Mini 2MP Plus listing, board 34 x 24 mm (Y)"),
    "CAM_PCB_H": (34.0, "VERIFY: Arducam Mini 2MP Plus listing, board 34 x 24 mm (Z)"),
    "CAM_PCB_T": (1.6, "VERIFY"),
    "CAM_HOLDER_SQ": (14.5, "VERIFY: S-mount (M12) holder base square"),
    "CAM_LENS_D": (14.0, "VERIFY: lens barrel outer diameter at the front"),
    "CAM_LENS_PROJ": (20.0, "VERIFY: PCB front face to lens front"),
    "CAM_OPT_OFF_Z": (3.0, "VERIFY: optical centre minus PCB centre, +Z = away from header"),
    "CAM_OPT_OFF_Y": (0.0, "VERIFY"),
    "CAM_BACK_POP": (3.0, "VERIFY: tallest part on camera PCB back"),
    "CAM_HDR_INSET": (2.0, "VERIFY: header row centre distance from bottom PCB edge"),
    "CAM_BARE_CORNER": (4.0, "VERIFY: bare square at each PCB corner (no parts, both faces)"),
    "CAM_HDR_PINS": (8, "Arducam Mini interface: CS MOSI MISO SCLK GND VCC SDA SCL"),
    # --- ESP32-S3-N16R8 dev board (DevKitC-1 style clone) ------------------
    "ESP_L": (69.0, "VERIFY: board length (becomes X)"),
    "ESP_W": (25.5, "VERIFY FIRST: board width (becomes Z); published figures disagree (25.4-28 mm)"),
    "ESP_T": (1.6, "VERIFY"),
    "ESP_TOP_POP": (3.4, "VERIFY: tallest part on top (module shield / USB-C)"),
    "ESP_HDR_LEN": (55.88, "VERIFY: 22 pins x 2.54"),
    "ESP_HDR_SPACER": (2.5, "VERIFY"),
    "ESP_USB_PROJ": (1.5, "VERIFY: USB-C shell overhang beyond PCB end"),
    "ESP_BARE_CORNER": (3.0, "VERIFY: bare corner square (component side) at all four corners"),
    "ESP_HDR_OFF_X": (0.0, "VERIFY: header-row centre minus board centre along the board length"),
    "ESP_USB_HALF_SPAN": (11.0, "VERIFY: half-span across the USB-C connector(s) at the USB end"),
    "USB_PLUG_T": (7.0, "VERIFY: thickness of YOUR programming cable's USB-C overmold"),
    "USB_PLUG_W": (12.4, "VERIFY: width of YOUR programming cable's USB-C overmold"),
    # --- Mini breadboard (wiring hub) --------------------------------------
    "BB_L": (47.0, "VERIFY: SYB-170 mini breadboard length (17 columns)"),
    "BB_W": (35.0, "VERIFY: width (2 x 5 rows + centre channel)"),
    "BB_T": (8.5, "VERIFY: thickness incl. adhesive backing"),
    "JUMPER_MALE_L": (14.0, "VERIFY: male Dupont housing length standing above the breadboard"),
    # --- Dupont / wiring ----------------------------------------------------
    "DUPONT_HOUSING_L": (14.0, "VERIFY: female housing length measured on YOUR jumpers"),
    "DUPONT_HOUSING_W": (2.6, "VERIFY"),
    "WIRE_STRAIGHT_EXIT": (6.0, "VERIFY: straight wire after the housing before bending"),
    "WIRE_BEND_R": (10.0, "VERIFY: first RELAXED bend radius of your jumper bundle"),
    "WIRE_STRAIN": (3.0, "strain-relief allowance"),
    # --- Power parts --------------------------------------------------------
    "BAT_L": (69.0, "VERIFY: Adafruit #354 lists 69 x 37 x 18 mm, length (becomes Z)"),
    "BAT_W": (37.0, "VERIFY: two cells side by side (becomes X)"),
    "BAT_T": (18.5, "VERIFY: one cell diameter + wrap (becomes Y). Adafruit lists 18 (rounded); 18650 cells are 18.0-18.6 plus ~0.1 wrap, so the model takes 18.5 and the foam takes up 18.0-19.0"),
    "BAT_CELL_D": (18.4, "VERIFY: 18650 cell diameter inside the wrap"),
    "CHG_L": (21.0, "VERIFY: Adafruit #6106 length along the USB-C axis (X)"),
    "CHG_W": (26.0, "VERIFY: width (Y)"),
    "CHG_H": (11.0, "VERIFY: PCB + tallest part (terminal block)"),
    "CHG_BARE_CORNER": (3.0, "VERIFY: bare square at the two PCB corners opposite the USB-C (both faces)"),
    "CHG_USB_OFF_Y": (-6.0, "VERIFY: USB-C centre minus board centre along Y"),
    "BTN_HOLE_D": (12.5, "VERIFY: panel cut-out for the 12 mm latching button"),
    "BTN_BODY_D": (15.0, "VERIFY: largest body/nut diameter behind the panel"),
    "BTN_DEPTH": (22.0, "VERIFY: panel inner face to end of terminals + solder"),
    # --- Hold-to-scan button (momentary, on the left side of the handle top) -----
    "SBTN_HOLE_D": (12.5, "VERIFY: panel cut-out for the 12 mm MOMENTARY (self-reset) scan button"),
    "SBTN_BODY_D": (15.0, "VERIFY: panel nut size across corners (needs turning room inside)"),
    "SBTN_BEZEL_D": (16.0, "VERIFY: front bezel/flange diameter (sits in the flat seat)"),
    "SBTN_DEPTH": (20.0, "VERIFY: panel inner face to end of the lugs + solder"),
    # --- Audio: I2S class-D amp + 28 mm speaker on the right head wall -----------
    "AMP_L": (19.4, "VERIFY: Adafruit #3006 MAX98357A lists 19.4 x 17.8 x 3.0 mm; long side (X)"),
    "AMP_W": (17.8, "VERIFY: short side (Z); the 7-pin header row runs along the top edge"),
    "AMP_PARTS_T": (1.4, "VERIFY: 3.0 mm listed total minus the 1.6 mm PCB (chip and passives)"),
    "AMP_TERM_W": (7.6, "VERIFY: 2-pin 3.5 mm screw terminal width along the bottom edge"),
    "AMP_TERM_D": (7.0, "VERIFY: terminal depth across the board edge"),
    "AMP_TERM_H": (8.5, "VERIFY: terminal height above the PCB"),
    "SPK_D": (28.0, "VERIFY: Adafruit #1890 mini metal speaker lists 28 mm diameter"),
    "SPK_T": (4.5, "VERIFY: Adafruit #1890 lists 4.5 mm height (frame + magnet)"),
    # --- Hardware -----------------------------------------------------------
    "M2_HEAD_D": (3.8, "VERIFY: screw head diameter (<= ~4)"),
    "FOAM_T": (0.8, "choose 0.5-1.0 mm non-conductive foam"),
}

# ---------------------------------------------------------------------------
# DESIGN values (choices, not measurements)
# ---------------------------------------------------------------------------
DESIGN: dict[str, float] = {
    "WALL": 2.0,
    # print colours: 2 = white body + ocean-blue panels, glow lines and details (the default);
    # 4 = white, ocean blue, cyan glow, graphite details (one AMS of four)
    "COLOURS": 2.0,
    # --- arc at the back (outer circle CO/RO minus inner circle CI/RI, cut at ARC_XCUT) ---
    "CO_X": 104.0, "CO_Z": 118.0, "RO": 114.0,
    "CI_X": 130.0, "CI_Z": 118.0, "RI": 94.0,
    "ARC_W": 72.0, "ARC_XCUT": 140.0, "ARC_R": 6.0,
    "ARMOUR_RAISE": 1.4, "ARMOUR_BAND": 9.0,       # raised side plates on the arc (outer relief only)
    "GLOW_LINE_IN": 6.4, "GLOW_LINE_OUT": 10.4,    # cyan line on each arc side, radii inside RO
    "GLOW_RING_W": 50.0,                           # cyan band on the arc's back face
    # --- head: one rounded pebble, flat top deck, camera in the nose ---------
    "HEAD_X0": 28.0, "HEAD_X1": 228.0, "HEAD_Z0": 146.0, "HEAD_Z1": 240.0,
    "HEAD_CHAMFER_X": 24.0, "HEAD_CHAMFER_Z": 30.0,  # lower front corner cut toward the handle
    "HEAD_W": 100.0, "HEAD_R": 38.0, "HEAD_SIDE_R": 17.0,
    "PANEL_INSET": 12.0, "PANEL_RAISE": 1.0, "PANEL_X0": 96.0,   # raised blue side panels
    # --- handle: upright, straight under the nose ------------------------------
    "GRIP_TOP_X": 200.0, "GRIP_TOP_Z": 150.0, "GRIP_BOT_X": 200.0, "GRIP_BOT_Z": 22.0,
    "GRIP_DEPTH": 50.0, "GRIP_W": 48.0, "GRIP_PROFILE_R": 20.0, "GRIP_R": 17.0, "GRIP_EXT": 12.0,
    # --- bottom bar: closes the loop ------------------------------------------
    "BAR_X0": 94.0, "BAR_X1": 226.0, "BAR_Z0": 4.0, "BAR_Z1": 34.0, "BAR_W": 72.6,  # just over ARC_W: the arc foot is buried (never coplanar)
    "BAR_PROFILE_R": 14.0, "BAR_R": 6.0,
    # --- top deck: raised rim, glowing bezel, touch window -------------------
    "DECK_RIM_RAISE": 1.6, "DECK_RIM_W": 6.0, "BEZEL_W": 1.6,
    "WINDOW_MARGIN": 1.0, "WINDOW_CHAMFER": 1.2,
    # --- camera in the nose ---------------------------------------------------
    "LENS_Z": 193.0, "LENS_RECESS": 3.0, "LENS_RADIAL_GAP": 1.0,
    "NOSE_DISH_R": 18.5, "NOSE_DISH_D": 4.0, "HALO_R_OUT": 15.5, "HALO_R_IN": 11.5,
    # --- display (glass up under the deck, long side along X, header at the rear) ---
    "DISP_X0": 76.0, "DISP_GLASS_GAP": 0.8,
    # --- ESP32 standing on end on the left head wall, USB-C DOWN through the floor ---
    "ESP_XC": 110.75, "ESP_Z0": 155.0, "ESP_WALL_GAP": 6.0, "PROG_CORRIDOR_L": 16.0,
    # --- breadboard on the left head wall, holes facing the seam --------------
    "BB_X0": 126.0, "BB_Z0": 172.0,
    # --- battery pack upright in the handle; charger at the BACK of the arc, USB-C facing back (-X) ---
    "BAT_AXIS_T": 0.47,  # pack centre as a fraction along the handle axis from the bottom
    "BAT_STOP_X0": 194.0,  # right-shell battery stops start here (the power trunk runs at X 186)
    "CHG_XB": -4.2, "CHG_Z0": 92.0, "CHG_CY": 0.0,  # USB-C end (back) of the charger PCB, in the arc below S2
    "USB_SLOT_W": 10.5, "USB_SLOT_H": 4.6, "USB_OVERMOLD_W": 13.6, "USB_OVERMOLD_H": 7.8,
    "USB_OVERMOLD_DEPTH": 2.0,
    # --- power button on the left side of the head, by the arc ----------------
    "BTN_X": 58.0, "BTN_Z": 186.0,
    # --- hold-to-scan button: thumb side of the handle top (right hand), like a push-to-talk key;
    #     nothing on the front of the handle, so it never reads as a trigger
    "SBTN_X": 200.0, "SBTN_Z": 132.0, "SBTN_SEAT": 0.6,
    # --- audio: speaker behind a grille in the right head panel, amp beside it ----
    "SPK_X": 160.0, "SPK_Z": 192.0, "GRILLE_HOLE_D": 1.6, "GRILLE_PITCH": 3.2, "GRILLE_R": 10.0,
    "AMP_X0": 116.0, "AMP_Z0": 172.0, "AMP_PAD_T": 2.0, "FENCE_T": 1.2,
    # --- retention ------------------------------------------------------------
    "SLOT_EXTRA": 0.2, "EDGE_GAP": 0.3, "BARE_MARGIN": 0.5, "JAW_T": 2.0, "CLIP_T": 1.4, "CLIP_HOOK": 0.8,
    # --- screws (M2 x 12 self-tapping into the LEFT boss; no inserts) ---------
    "M2_CLEAR_D": 2.4, "M2_PILOT_D": 1.7, "M2_WELL_D": 4.6, "BOSS_D": 7.0,
    "SCREW_SEAT_TO_SEAM": 4.0, "SCREW_LEN": 12.0, "HEAD_RECESS": 0.4,
    # --- seam lip (on RIGHT) / groove (in LEFT) + boss locating stubs -----------
    "LIP_H": 1.6, "LIP_CLEAR": 0.2,
    # --- cable routes / printer -----------------------------------------------
    "ROUTE_R": 5.0, "TRUNK_R": 3.5, "TRUNK_Y": 15.0, "BED": 256.0, "BED_MARGIN": 8.0,
}

# Screw positions (X, Z): shell-to-shell only, each column clear of every module.
SCREWS: list[tuple[str, float, float]] = [
    ("S1_arc_top", 40.0, 172.0),
    ("S2_arc_back", 0.0, 118.0),
    ("S3_arc_low", 40.0, 36.0),
    ("S4_nose_top", 206.0, 226.0),
    ("S5_nose_low", 206.0, 160.0),
    ("S6_floor_rear", 86.0, 152.0),
    ("S7_loop_foot", 122.0, 17.0),
    ("S8_floor_front", 176.0, 151.0),
    ("S9_handle_foot", 178.0, 22.0),
]


class P:
    """Attribute access to every parameter; tracks unverified measurements."""

    def __init__(self) -> None:
        self._measured = copy.deepcopy(MEASURED)
        self._design = dict(DESIGN)
        self.unverified: list[str] = []
        self._load_overrides()
        for k, (v, src) in self._measured.items():
            setattr(self, k, float(v))
            if src.upper().startswith("VERIFY"):
                self.unverified.append(k)
        for k, v in self._design.items():
            setattr(self, k, float(v))
        self.screws = list(SCREWS)
        self._derive()

    def _load_overrides(self) -> None:
        if not MEAS_FILE.exists():
            return
        data = tomllib.loads(MEAS_FILE.read_text())
        for k, v in data.get("measured", {}).items():
            if k not in self._measured:
                raise KeyError(f"{MEAS_FILE.name}: unknown measurement {k}")
            self._measured[k] = (float(v), "MEASURED (my_units.toml)")
        for k, v in data.get("design", {}).items():
            if k not in self._design:
                raise KeyError(f"{MEAS_FILE.name}: unknown design value {k}")
            self._design[k] = float(v)

    def _derive(self) -> None:
        import math
        self.PLUG_DEPTH = self.DUPONT_HOUSING_L + self.DISP_HDR_SPACER
        self.WIRE_FIELD = (self.PLUG_DEPTH + self.WIRE_STRAIGHT_EXIT
                           + self.WIRE_BEND_R + self.WIRE_STRAIN)
        self.SEAM_Y = 0.0
        # head inner faces
        self.HEAD_IN_TOP = self.HEAD_Z1 - self.WALL
        self.HEAD_IN_BOT = self.HEAD_Z0 + self.WALL
        self.INNER_SIDE_Y = self.HEAD_W / 2 - self.WALL
        # display: glass up, PCB long side along X, header at the rear end (X0)
        self.DISP_GLASS_TOP_Z = self.HEAD_IN_TOP - self.DISP_GLASS_GAP
        self.DISP_PCB_TOP_Z = self.DISP_GLASS_TOP_Z - self.DISP_GLASS_STACK
        self.DISP_PCB_BOT_Z = self.DISP_PCB_TOP_Z - self.DISP_PCB_T
        self.DISP_X1 = self.DISP_X0 + self.DISP_PCB_H
        self.DISP_CX = self.DISP_X0 + self.DISP_PCB_H / 2
        # camera in the nose, looking +X
        self.CAM_AXIS_Z = self.LENS_Z
        self.APEX_X = self.HEAD_X1                      # nose front
        self.CAM_LENS_FRONT_X = self.APEX_X - self.LENS_RECESS   # lens front 1 mm proud of the dish floor
        self.DISH_FACE_X = self.APEX_X - self.NOSE_DISH_D
        self.CAM_PCB_FRONT_X = self.CAM_LENS_FRONT_X - self.CAM_LENS_PROJ
        self.CAM_PCB_BACK_X = self.CAM_PCB_FRONT_X - self.CAM_PCB_T
        self.CAM_PCB_CZ = self.CAM_AXIS_Z - self.CAM_OPT_OFF_Z
        # ESP32 standing on end on the left wall: component side to the wall, headers +Y, USB-C down
        self.ESP_TOP_FACE_Y = -self.INNER_SIDE_Y + self.ESP_WALL_GAP + self.ESP_TOP_POP
        self.ESP_BACK_FACE_Y = self.ESP_TOP_FACE_Y + self.ESP_T
        self.ESP_X0 = self.ESP_XC - self.ESP_W / 2
        self.ESP_X1 = self.ESP_XC + self.ESP_W / 2
        self.ESP_Z1 = self.ESP_Z0 + self.ESP_L
        self.ESP_CZ = self.ESP_Z0 + self.ESP_L / 2
        # breadboard on the left wall, holes facing +Y
        self.BB_FACE_Y = -self.INNER_SIDE_Y + self.BB_T
        self.BB_X1 = self.BB_X0 + self.BB_L
        self.BB_Z1 = self.BB_Z0 + self.BB_W
        # handle axis
        gx, gz = self.GRIP_TOP_X - self.GRIP_BOT_X, self.GRIP_TOP_Z - self.GRIP_BOT_Z
        self.GRIP_RAKE = math.degrees(math.atan2(gx, gz))
        t = self.BAT_AXIS_T
        self.BAT_CX = self.GRIP_BOT_X + gx * t
        self.BAT_CZ = self.GRIP_BOT_Z + gz * t
        self.GRIP_X0 = self.GRIP_BOT_X - self.GRIP_DEPTH / 2
        self.GRIP_X1 = self.GRIP_BOT_X + self.GRIP_DEPTH / 2
        # charger: USB-C end at the back (CHG_X0 = CHG_XB), slots at the front end (CHG_X1)
        self.CHG_X0 = self.CHG_XB
        self.CHG_X1 = self.CHG_XB + self.CHG_L
        # scan button (left side of the handle), audio (right head wall)
        self.SBTN_WALL_Y = -(self.GRIP_W / 2 - self.WALL)
        self.SPK_FACE_Y = self.INNER_SIDE_Y - self.FOAM_T          # speaker front, on a foam gasket
        self.AMP_PCB_Y1 = self.INNER_SIDE_Y - self.AMP_PAD_T        # PCB back face, on a foam pad
        self.AMP_PCB_Y0 = self.AMP_PCB_Y1 - 1.6
        self.AMP_X1 = self.AMP_X0 + self.AMP_L
        self.AMP_Z1 = self.AMP_Z0 + self.AMP_W
        # body bounds for checks
        self.BODY_Y = self.HEAD_W + 2 * self.PANEL_RAISE
        self.BODY_X = self.HEAD_X1 - (self.CO_X - self.RO)
        self.BODY_Z = self.HEAD_Z1 + self.DECK_RIM_RAISE - self.BAR_Z0

    def report(self) -> str:
        lines = ["Unverified measurements (edit measurements/my_units.toml):"]
        for k in self.unverified:
            lines.append(f"  {k:22s} = {getattr(self, k):8.2f}   ({self._measured[k][1]})")
        return "\n".join(lines)


def load() -> P:
    return P()


if __name__ == "__main__":
    p = load()
    print(p.report())
    print(f"wire field depth behind a header: {p.WIRE_FIELD:.1f} mm")
