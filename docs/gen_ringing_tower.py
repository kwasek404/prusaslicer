#!/usr/bin/env python3
"""Generate the Klipper ringing tower G-code for a calibrated material.

Slices the Klipper ringing test model with the repository's printer, print and
filament profiles, then inserts the tuning tower preamble from the Klipper
resonance documentation (docs/Resonance_Compensation.md, section "Tuning").

Slice recipe from that section: 0.2 mm layers, 2 perimeters, no infill and no
top or bottom solid layers, external perimeters at 80 mm/s, minimum layer time
below 3 s, dynamic acceleration control off. Gap fill and thin walls are turned
off explicitly so the 0.15 mm wall gap the on mode measures stays open. The
model is 120x120x60 mm with X and Y reference marks at the back, and it must
not be rotated.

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
measures resonance frequencies. "on" restores the shaper configured in the
active [input_shaper] section with an explicit SET_INPUT_SHAPER line, turning
the same tower into a max_accel validation: the height where ringing reappears
and the height where the 0.15 mm wall gap starts widening together set
max_accel. Pressure advance is disabled in both modes.

Read the result off the tower: acceleration rises by 500 mm/s^2 every 5 mm
starting at 1500 mm/s^2. Klipper computes the step from the absolute gcode Z
inside klippy/extras/tuning_tower.py: the value is
start + step_delta * floor(z / step_height), and z carries no offset unless
SKIP is set. No SKIP is passed here, so the bands break at Z = 0, 5, 10 ... 55
and ACCEL = 1500 + floor(Z / 5) * 500. The G1 Y20 Z1 park move at the end of
the start macro does not shift the band index, it only sets where the first
extrusion begins. The last tower layer sits at Z = 60.0, which floor() places
in band 12 at 7500 mm/s^2.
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

# Keys that make PrusaSlicer 2.9.6 segfault when the profile is loaded.
CRASHING_KEYS = ("bed_temperature_extruder", "wipe_tower_extruder")

# The active [input_shaper] section of the deployed config is the only source of
# the values the "on" mode restores in the G-code.
PRINTER_CFG = REPO_ROOT / "klipper" / "printer.cfg"
SHAPER_KEYS = ("shaper_freq_x", "shaper_freq_y", "shaper_type")
SHAPER_TYPES = ("zv", "mzv", "zvd", "ei", "2hump_ei", "3hump_ei")

# Tuning sequence, in this exact order, immediately after the start sequence.
# The shaper reset belongs to the resonance measurement only. The "on" mode
# emits an explicit restore of the configured shaper instead, because an
# earlier SET_INPUT_SHAPER SHAPER_FREQ_X=0 stays in RAM until Klipper restarts
# and the tower would otherwise print without any shaping.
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
HEADER_OFF = (
    "; ===== INPUT SHAPER DISABLED, RESONANCE MEASUREMENT PRINT =====",
    "; Mode: --shaper off (default). The tuning preamble resets the shaper to",
    "; zero frequency, so the tower measures resonance frequencies without any",
    "; compensation.",
    "; Pressure advance is disabled. Do NOT use this print to validate",
    "; max_accel.",
)


def header_on(shaper):
    """Banner naming the shaper values the preamble restores."""
    return (
        "; ===== INPUT SHAPER ACTIVE, MAX_ACCEL VALIDATION PRINT =====",
        "; Mode: --shaper on. The preamble restores the shaper configured in",
        f"; klipper/printer.cfg: shaper_type={shaper['shaper_type']}, "
        f"shaper_freq_x={shaper['shaper_freq_x']}, "
        f"shaper_freq_y={shaper['shaper_freq_y']}.",
        "; An earlier SET_INPUT_SHAPER SHAPER_FREQ_X=0 would otherwise persist",
        "; in RAM until Klipper restarts, and the tower would print with no",
        "; shaping while claiming to validate max_accel.",
        "; This is the second pass over the same tower, not a resonance",
        "; measurement: read the height where ringing reappears and the height",
        "; where the 0.15 mm wall gap starts widening, they set max_accel.",
        "; Pressure advance is still disabled by the preamble.",
    )


def read_input_shaper(path):
    """Active [input_shaper] values, or a clean exit when the mode cannot run."""
    section = None
    values = {}
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("["):
            section = line.strip("[]").strip()
            continue
        if section != "input_shaper":
            continue
        match = re.match(r"^([A-Za-z0-9_]+)\s*[:=]\s*(.+)$", line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if key in SHAPER_KEYS:
            values[key] = value

    invalid = []
    if "shaper_type" in values and values["shaper_type"] not in SHAPER_TYPES:
        invalid.append("shaper_type")
    for key in ("shaper_freq_x", "shaper_freq_y"):
        if key in values:
            try:
                if float(values[key]) <= 0:
                    invalid.append(key)
            except ValueError:
                invalid.append(key)
    missing = [key for key in SHAPER_KEYS if key not in values]
    if missing or invalid:
        sys.exit(
            f"--shaper on requires an active [input_shaper] section in {path} "
            "with shaper_freq_x, shaper_freq_y and shaper_type set\n"
            f"missing or unusable: {', '.join(missing + invalid)}\n"
            "--shaper off is the resonance measurement mode: it resets the "
            "shaper itself and needs no configured values"
        )
    return values


def build_preamble(shaper, shaper_cfg=None):
    """Tuning preamble for the mode, in the order Klipper expects it."""
    lines = list(PREAMBLE_HEAD)
    if shaper == "off":
        lines.append(SHAPER_RESET)
    else:
        lines.append(
            f"SET_INPUT_SHAPER SHAPER_TYPE={shaper_cfg['shaper_type']} "
            f"SHAPER_FREQ_X={shaper_cfg['shaper_freq_x']} "
            f"SHAPER_FREQ_Y={shaper_cfg['shaper_freq_y']}"
        )
    lines.append(TUNING_TOWER_COMMAND)
    return lines


# Commands that must not appear outside the preamble. Slicer side acceleration
# or speed factor control would fight the tuning tower.
FORBIDDEN = ("M201", "M203", "M204", "M205", "M220", "SET_VELOCITY_LIMIT")

# The documentation asks for zero infill and zero solid layers, so any infill
# role means the slice overrides above did not take effect.
INFILL_MARKERS = (
    ";TYPE:Internal infill",
    ";TYPE:Solid infill",
    ";TYPE:Top solid infill",
    ";TYPE:Bridge infill",
)

# Roles that would fill the 0.15 mm wall gap the on mode is built to measure.
# The print profile enables thin_walls and gap_fill_enabled, so slice_model()
# turns both off. Their appearance means the override did not take effect and
# the measurement feature is gone.
GAP_MARKERS = (";TYPE:Gap fill", ";TYPE:Ironing")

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
        "frequencies, on restores the configured shaper and validates max_accel"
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
shaper_cfg = read_input_shaper(PRINTER_CFG) if args.shaper == "on" else None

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
        # PrusaSlicer 2.9.6 folds thin walls into gap fill, and the 0.15 mm
        # wall gap is the second max_accel criterion of the on mode. Both have
        # to be off or the slicer may fill the gap this tower measures.
        "--gap-fill-enabled=0",
        "--thin-walls=0",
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
    for marker in GAP_MARKERS:
        if any(marker in line for line in out_lines):
            sys.exit(
                f"{marker} present, the gap fill and thin wall overrides did "
                "not take effect and the 0.15 mm wall gap was filled"
            )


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

header = list(HEADER_OFF if args.shaper == "off" else header_on(shaper_cfg))
preamble = build_preamble(args.shaper, shaper_cfg)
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
band = int(max(0.0, z_top) // 5)
top_accel = 1500 + band * 500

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
    "Acceleration: ACCEL = 1500 + floor(Z / 5) * 500, bands break at "
    f"Z = 0, 5, 10 ... Top layer Z = {z_top:.1f}mm is band {band} at "
    f"{top_accel}mm/s^2"
)
print(f"STL: {stl_path}")
print(f"Output: {output_path}")
