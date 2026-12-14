#!/usr/bin/env python3
"""Generate the Klipper ringing tower G-code for a calibrated material.

Slices the Klipper ringing test model with the repository's printer, print and
filament profiles, then inserts the tuning tower preamble from the Klipper
resonance documentation (docs/Resonance_Compensation.md, section "Tuning").

Slice recipe from that section: 0.2 mm layers, 2 perimeters, no infill and no
top or bottom solid layers, external perimeters at 80 mm/s, minimum layer time
below 3 s, dynamic acceleration control off. The model is 120x120x60 mm with X
and Y reference marks at the back, and it must not be rotated.

The print profile is a sanitized copy of
"0.2 mm NORMAL (0.4 mm nozzle) @CREALITY - Kopiuj". PrusaSlicer 2.9.6
segfaults on that profile because of bed_temperature_extruder = 0 and
wipe_tower_extruder = 0, so those two keys are stripped into a temporary copy
before slicing. The profile in the repository is not modified.

The preamble goes after the start macro and after the filament start gcode,
because the filament gcode issues SET_PRESSURE_ADVANCE ADVANCE=0.68. The last
pressure advance command in the stream has to be ADVANCE=0, otherwise the
tower prints with pressure advance enabled.

The tower has two modes. "off" (the default) resets the input shaper and
measures resonance frequencies. "on" leaves the shaper configured in
[input_shaper] ACTIVE, turning the same tower into a max_accel validation: the
height where ringing reappears and the height where the 0.15 mm wall gap starts
widening together set max_accel. Pressure advance is disabled in both modes.

Read the result off the tower: acceleration rises by 500 mm/s^2 every 5 mm
starting at 1500 mm/s^2. Klipper measures that step from the Z position at the
moment TUNING_TOWER is issued, which is the parking height the start macro
leaves behind (G1 Y20 Z1 in START_PRINT_STAGE_TWO_04), so the bands break at
Z = 1.0, 6.0, 11.0 ... and ACCEL = 1500 + floor((Z - 1.0) / 5) * 500. The last
band, 56 to 60 mm, runs at 7000 mm/s^2, the top of the range the documentation
states.
"""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from calib_profiles import MATERIALS

REPO_ROOT = Path(__file__).resolve().parent.parent
PRINTER_PROFILE = (
    REPO_ROOT / "printer" / "Creality Ender-3 BLTouch (0.4 mm nozzle) Klipper.ini"
)
PRINT_PROFILE = (
    REPO_ROOT / "print" / "0.2 mm NORMAL (0.4 mm nozzle) @CREALITY - Kopiuj.ini"
)
FILAMENT_PROFILES = {
    "asa": "ABS ASA @ENDER3.ini",
    "petg": "Fiberlogy PETG @ENDER3.ini",
}

DEFAULT_STL = Path("/home/kwasek/klipper/docs/prints/ringing_tower.stl")
STL_URL = "https://www.klipper3d.org/prints/ringing_tower.stl"

# Slice parameters fixed by the resonance documentation.
LAYER_HEIGHT = 0.2
PERIMETERS = 2
EXTERNAL_PERIMETER_SPEED = 80
BED_CENTER = (113.0, 116.5)

# Height the start macro parks the nozzle at (G1 Y20 Z1 in
# START_PRINT_STAGE_TWO_04). TUNING_TOWER steps relative to the Z it is issued
# at, so the acceleration bands start here instead of at Z 0.
START_PARK_Z = 1.0

# Keys that make PrusaSlicer 2.9.6 segfault when the profile is loaded.
CRASHING_KEYS = ("bed_temperature_extruder", "wipe_tower_extruder")

# Tuning sequence, in this exact order, immediately after the start sequence.
# The shaper reset belongs to the resonance measurement only. With the shaper on
# it would defeat the print, so that mode omits the line entirely.
PREAMBLE_HEAD = (
    "SET_VELOCITY_LIMIT MINIMUM_CRUISE_RATIO=0",
    "SET_PRESSURE_ADVANCE ADVANCE=0",
)
SHAPER_RESET = "SET_INPUT_SHAPER SHAPER_FREQ_X=0 SHAPER_FREQ_Y=0"
TUNING_TOWER_COMMAND = (
    "TUNING_TOWER COMMAND=SET_VELOCITY_LIMIT PARAMETER=ACCEL "
    "START=1500 STEP_DELTA=500 STEP_HEIGHT=5"
)

# Mode banners, prepended to the G-code so a raw file carries its mode.
HEADERS = {
    "off": (
        "; ===== INPUT SHAPER DISABLED, RESONANCE MEASUREMENT PRINT =====",
        "; Mode: --shaper off (default). The tuning preamble resets the shaper to",
        "; zero frequency, so the tower measures resonance frequencies without any",
        "; compensation.",
        "; Pressure advance is disabled. Do NOT use this print to validate",
        "; max_accel.",
    ),
    "on": (
        "; ===== INPUT SHAPER ACTIVE, MAX_ACCEL VALIDATION PRINT =====",
        "; Mode: --shaper on. No shaper reset line is emitted, so the shaper",
        "; configured in [input_shaper] stays active. This is the second pass",
        "; over the same tower, not a resonance measurement: read the height where",
        "; ringing reappears and the height where the 0.15 mm wall gap starts",
        "; widening, they set max_accel.",
        "; Pressure advance is still disabled by the preamble.",
    ),
}


def build_preamble(shaper):
    """Tuning preamble for the mode, in the order Klipper expects it."""
    lines = list(PREAMBLE_HEAD)
    if shaper == "off":
        lines.append(SHAPER_RESET)
    lines.append(TUNING_TOWER_COMMAND)
    return lines


# Commands that must not appear outside the preamble. Slicer side acceleration
# or speed factor control would fight the tuning tower.
FORBIDDEN = ("M201", "M203", "M204", "M205", "M220", "SET_VELOCITY_LIMIT")

# The documentation asks for zero infill and zero top layers, so any infill role
# means the slice overrides above did not take effect.
INFILL_MARKERS = (
    ";TYPE:Internal infill",
    ";TYPE:Solid infill",
    ";TYPE:Top solid infill",
    ";TYPE:Bridge infill",
)

# Lines that set up material behavior at the start of the print.
SETUP_PREFIXES = ("SET_PRESSURE_ADVANCE", "SET_RETRACTION", "M221")

parser = argparse.ArgumentParser(description="Klipper ringing tower")
parser.add_argument("--material", choices=sorted(MATERIALS), default="asa")
parser.add_argument(
    "--shaper",
    choices=("off", "on"),
    default="off",
    help=(
        "off (default): reset the input shaper and measure resonance "
        "frequencies, on keeps the configured shaper and validates max_accel"
    ),
)
parser.add_argument(
    "--stl",
    default=str(DEFAULT_STL),
    help=f"ringing tower STL (default: {DEFAULT_STL}, also at {STL_URL})",
)
parser.add_argument(
    "--output",
    default=None,
    help="output G-code path (default: /tmp/ringing_tower_<material>.gcode)",
)
args = parser.parse_args()
mat = MATERIALS[args.material]

stl_path = Path(args.stl)
output_path = Path(args.output or f"/tmp/ringing_tower_{args.material}.gcode")
filament_profile = REPO_ROOT / "filament" / FILAMENT_PROFILES[args.material]


def sanitize_print_profile(dest):
    """Write the print profile without the keys that crash PrusaSlicer."""
    kept = []
    for line in PRINT_PROFILE.read_text().splitlines():
        key = line.split("=", 1)[0].strip()
        if key in CRASHING_KEYS:
            continue
        kept.append(line)
    dest.write_text("\n".join(kept) + "\n")


def slice_model(print_profile, raw_gcode):
    """Run the PrusaSlicer CLI and export the raw G-code."""
    cmd = [
        "prusa-slicer",
        "-g",
        "--load",
        str(PRINTER_PROFILE),
        "--load",
        str(filament_profile),
        "--load",
        str(print_profile),
        f"--layer-height={LAYER_HEIGHT}",
        f"--first-layer-height={LAYER_HEIGHT}",
        f"--perimeters={PERIMETERS}",
        f"--external-perimeter-speed={EXTERNAL_PERIMETER_SPEED}",
        "--fill-density=0%",
        "--top-solid-layers=0",
        "--bottom-solid-layers=0",
        "--support-material=0",
        # Material set values, pinned so the profiles and the material set
        # cannot drift apart.
        f"--first-layer-temperature={mat['nozzle_temp']}",
        f"--temperature={mat['nozzle_temp']}",
        f"--first-layer-bed-temperature={mat['bed_temp_first']}",
        f"--bed-temperature={mat['bed_temp_rest']}",
        f"--min-fan-speed={mat['fan_pct']}",
        f"--max-fan-speed={mat['fan_pct']}",
        # A layer time target would slow the external perimeter down, and the
        # documentation caps it at 3 s.
        "--slowdown-below-layer-time=0",
        "--min-print-speed=0",
        "--dont-arrange",
        f"--center={BED_CENTER[0]},{BED_CENTER[1]}",
        "-o",
        str(raw_gcode),
        str(stl_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        tail = "\n".join(detail[-5:])
        sys.exit(
            f"slicer failed with exit code {result.returncode}\n{tail}\n"
            "exit code 139 is the known PrusaSlicer 2.9.6 segfault on the "
            "bed_temperature_extruder / wipe_tower_extruder keys"
        )


def find_insert_index(lines):
    """Index right before the first extrusion, past all start sequence lines."""
    first_extrusion = None
    for i, line in enumerate(lines):
        if re.match(r"^G1\b.*\bE[0-9.]", line):
            first_extrusion = i
            break
    if first_extrusion is None:
        sys.exit("slicer output contains no extrusion move")

    start_macro = None
    setup = None
    for i in range(first_extrusion):
        stripped = lines[i].strip()
        if stripped.startswith("START_PRINT_STAGE_TWO"):
            start_macro = i
        elif stripped.startswith(SETUP_PREFIXES):
            setup = i
    if start_macro is None:
        sys.exit("slicer output contains no START_PRINT_STAGE_TWO macro call")
    # The filament start gcode comes later than the macro, so a preamble placed
    # after it keeps SET_PRESSURE_ADVANCE ADVANCE=0 as the last PA command.
    return max(start_macro, setup if setup is not None else 0) + 1


def verify(out_lines, preamble_start, preamble):
    """Reject output that would defeat the tuning tower."""
    preamble_end = preamble_start + len(preamble)
    outside = [
        line
        for i, line in enumerate(out_lines)
        if not preamble_start <= i < preamble_end
    ]
    for token in FORBIDDEN:
        hits = [line for line in outside if token in line]
        if hits:
            sys.exit(f"{token} found outside the preamble: {hits[0]}")
    if out_lines[preamble_start:preamble_end] != preamble:
        sys.exit("preamble is not in place")
    if sum(1 for line in out_lines if "TUNING_TOWER" in line) != 1:
        sys.exit("TUNING_TOWER must appear exactly once")
    for marker in INFILL_MARKERS:
        if any(marker in line for line in out_lines):
            sys.exit(f"{marker} present, the tower must print walls only")


if not stl_path.is_file():
    sys.exit(
        f"ringing tower STL not found: {stl_path}\n"
        f"download it from {STL_URL} and pass --stl <path>"
    )
with tempfile.TemporaryDirectory(prefix="ringing_tower_") as tmp:
    tmp_profile = Path(tmp) / "print_profile.ini"
    raw_gcode = Path(tmp) / "raw.gcode"
    sanitize_print_profile(tmp_profile)
    slice_model(tmp_profile, raw_gcode)
    raw_lines = raw_gcode.read_text().splitlines()

header = list(HEADERS[args.shaper])
preamble = build_preamble(args.shaper)
insert_index = find_insert_index(raw_lines)
out_lines = (
    header
    + raw_lines[:insert_index]
    + preamble
    + raw_lines[insert_index:]
)
verify(out_lines, len(header) + insert_index, preamble)

output_path.write_text("\n".join(out_lines) + "\n")

z_values = [
    float(line.split(":", 1)[1])
    for line in out_lines
    if re.match(r"^;Z:[0-9.]+$", line)
]
z_top = max(z_values)
steps = int(max(0.0, z_top - START_PARK_Z) // 5)
top_accel = 1500 + steps * 500
band_start = START_PARK_Z + steps * 5

print(f"Generated {len(out_lines)} lines, {len(z_values)} layers")
shaper_state = (
    "DISABLED (resonance measurement)"
    if args.shaper == "off"
    else "ACTIVE (max_accel validation)"
)
print(f"Input shaper: {shaper_state}")
print(f"Layer height: {LAYER_HEIGHT}mm, perimeters: {PERIMETERS}")
print(f"External perimeter speed: {EXTERNAL_PERIMETER_SPEED}mm/s")
print(f"Tower height: {z_top:.1f}mm")
print(
    f"Acceleration bands break at Z = {START_PARK_Z:.1f} + 5k, last band "
    f"{band_start:.1f}-{z_top:.1f}mm at {top_accel}mm/s^2"
)
print(f"STL: {stl_path}")
print(f"Output: {output_path}")
