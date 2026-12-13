#!/usr/bin/env python3
"""Generate temperature tower test G-code.

Single column pair: two 8x8mm columns with a 6mm gap, 30mm tall in 3 bands of
10mm. Each band prints at its own nozzle temperature. Stringing and surface
finish in the gap and on the walls reveal the best temperature.

Material values (nozzle and bed temperature, fan, pressure advance, EM,
retraction) come from the selected material set in calib_profiles.py. Band
temperatures come from --temps.

The nozzle settles at each band change via M104 followed by M109, so the
printer waits at the band boundary before laying down the first layer of the
new band.

Identification: three tick groups are printed on the bed in front of the left
column on layers 0, 1 and 2 only - one tick for band 1 (bottom), two for band 2
(middle), three for band 3 (top). Ticks never print above layer 2 because they
lie outside the column footprint and would extrude in mid-air.

Read result: pick the band with the cleanest gap (least stringing) and the
smoothest walls. Band 1 = bottom 10mm, band 2 = middle 10mm, band 3 = top.

Output: /tmp/calib_<material>_temp_tower.gcode
"""

import argparse
import math

from calib_profiles import MATERIALS

DEFAULT_TEMPS = {"asa": "260,255,250", "petg": "255,250,245"}

parser = argparse.ArgumentParser(description="Temperature tower test")
parser.add_argument("--material", choices=sorted(MATERIALS), default="asa")
parser.add_argument(
    "--temps",
    default=None,
    help="Comma-separated band temperatures, bottom to top. "
    "Default per material: "
    + ", ".join(f"{k}={v}" for k, v in sorted(DEFAULT_TEMPS.items())),
)
args = parser.parse_args()
mat = MATERIALS[args.material]

layer_height = mat["test_layer"]
line_width = 0.45
filament_d = 1.75
nozzle_temp = mat["nozzle_temp"]
bed_temp_first = mat["bed_temp_first"]
bed_temp_rest = mat["bed_temp_rest"]
pressure_advance = mat["pressure_advance"]
em_pct = mat["em_pct"]
fan_pct = mat["fan_pct"]
retract_length = mat["retract_length"]
retract_speed = mat["retract_speed"]

total_height = 30.0
band_height = 10.0
n_bands = 3

temps_str = args.temps if args.temps is not None else DEFAULT_TEMPS.get(
    args.material, f"{nozzle_temp},{nozzle_temp - 5},{nozzle_temp - 10}"
)
band_temps = [int(t) for t in temps_str.split(",")]
if len(band_temps) != n_bands:
    parser.error(f"--temps needs exactly {n_bands} values, got {len(band_temps)}")

column_size = 8.0
column_gap = 6.0
n_perimeters = 2

speed_perim = 40
speed_first = 20
speed_travel = 200

cx = 115.0
cy = 115.0
col_left_cx = cx - (column_gap / 2 + column_size / 2)
col_right_cx = cx + (column_gap / 2 + column_size / 2)
half = column_size / 2

filament_area = math.pi * (filament_d / 2) ** 2
e_per_mm = (layer_height * line_width) / filament_area

n_layers = int(total_height / layer_height)
fan_s = int(round(fan_pct * 255 / 100))

# Tick legend rows in front of the left column: band 1 at the left, band 3 at
# the right. The rightmost tick stays clear of the 6mm gap.
front_y = cy - half
tick_len = 1.5  # short enough to clear the travel detour at detour_y
tick_spacing = 2.0
legend_centers = [col_left_cx - 9.0, col_left_cx - 4.0, col_left_cx + 1.0]

detour_y = cy - half - 3.0

min_x = int(legend_centers[0]) - 2
max_x = int(col_right_cx + half) + 1
min_y = int(detour_y) - 1
max_y = int(cy + half) + 1

lines = []
lines.append(f"; Temperature Tower Test - {mat['label']}")
lines.append(f"; {n_bands} bands of {band_height}mm: {', '.join(f'{t}C' for t in band_temps)}")
lines.append(f"; Each band: two {column_size}x{column_size}mm columns, {column_gap}mm gap")
lines.append(f"; Height: {total_height}mm ({n_layers} layers at {layer_height}mm)")
lines.append(f"; PA={pressure_advance}, EM={em_pct}%, Fan={fan_pct}%")
lines.append(f"; Retraction: {retract_length}mm at {retract_speed}mm/s (firmware)")
lines.append("; Ticks in front of the left column: 1 = band 1 (bottom), 2 = band 2, 3 = band 3")
lines.append("")

lines.append(f"SET_PRESSURE_ADVANCE ADVANCE={pressure_advance}")
lines.append(f"SET_RETRACTION RETRACT_LENGTH={retract_length} RETRACT_SPEED={retract_speed} UNRETRACT_SPEED={retract_speed}")
lines.append(f"M221 S{em_pct}")
lines.append("")

lines.append("M190 S0")
lines.append("M104 S0")
lines.append("M107")
lines.append(f"START_PRINT_STAGE_ONE BED_TEMP={bed_temp_first}")
lines.append("G4 P60000")
lines.append(
    f"START_PRINT_STAGE_TWO_04 EXTRUDER_TEMP={nozzle_temp}"
    f" MESH_AREA_START_X={min_x} MESH_AREA_START_Y={min_y}"
    f" MESH_AREA_END_X={max_x} MESH_AREA_END_Y={max_y}"
)
lines.append("")
lines.append("M83")
lines.append("G21")
lines.append("G90")
lines.append("")


def draw_column(col_cx, is_first, skip_approach=False, seam_side="left", approach_via=()):
    result = []
    f_print = int(speed_first * 60 if is_first else speed_perim * 60)

    for p in reversed(range(n_perimeters)):
        offset = p * line_width
        x0 = col_cx - half + offset
        y0 = cy - half + offset
        x1 = col_cx + half - offset
        y1 = cy + half - offset

        side_x = x1 - x0
        side_y = y1 - y0
        e_x = round(side_x * e_per_mm, 4)
        e_y = round(side_y * e_per_mm, 4)

        is_first_perim = (p == n_perimeters - 1)

        if seam_side == "left":
            start = (x0, y0)
            path = [(x1, y0, e_x), (x1, y1, e_y), (x0, y1, e_x), (x0, y0, e_y)]
        else:
            start = (x1, y0)
            path = [(x0, y0, e_x), (x0, y1, e_y), (x1, y1, e_x), (x1, y0, e_y)]

        if is_first_perim and not skip_approach:
            result.append("G10")
            for wx, wy in approach_via:
                result.append(f"G1 X{wx:.3f} Y{wy:.3f} F{int(speed_travel * 60)}")
            result.append(f"G1 X{start[0]:.3f} Y{start[1]:.3f} F{int(speed_travel * 60)}")
            result.append("G11")
        elif not is_first_perim:
            result.append(f"G1 X{start[0]:.3f} Y{start[1]:.3f} F{int(speed_travel * 60)}")

        for px, py, e in path:
            result.append(f"G1 X{px:.3f} Y{py:.3f} E{e} F{f_print}")
    return result


def draw_tick_group(group_cx, n_ticks, is_first):
    result = []
    total_width = (n_ticks - 1) * tick_spacing
    start_x = group_cx - total_width / 2
    f = int(speed_first * 60 if is_first else speed_perim * 60)
    ty0 = front_y - 0.5
    ty1 = ty0 - tick_len
    e = round(tick_len * e_per_mm, 4)

    for t in range(n_ticks):
        tx = start_x + t * tick_spacing
        result.append("G10")
        result.append(f"G1 Y{ty0:.3f} F{int(speed_travel * 60)}")
        result.append(f"G1 X{tx:.3f} F{int(speed_travel * 60)}")
        result.append("G11")
        result.append(f"G1 X{tx:.3f} Y{ty1:.3f} E{e} F{f}")
    return result


prev_band = -1
for layer_num in range(n_layers):
    z = round((layer_num + 1) * layer_height, 3)
    is_first = (layer_num == 0)
    band = min(n_bands - 1, int(z // band_height))

    lines.append(f"; Layer {layer_num}, Z={z:.3f}, band {band + 1} temp={band_temps[band]}C")
    lines.append(f"G1 Z{z:.3f} F300")

    if band != prev_band:
        band_no = band + 1
        temp = band_temps[band]
        lines.append(f"; === Band {band_no}, temp {temp} C ===")
        lines.append(f"M104 S{temp}")
        lines.append(f"M109 S{temp}")
        prev_band = band

    if layer_num == 1:
        lines.append(f"M140 S{bed_temp_rest}")
        lines.append(f"M106 S{fan_s}")

    lines.extend(draw_column(
        col_left_cx,
        is_first,
        seam_side="left",
        approach_via=[
            (col_right_cx + half, detour_y),
            (col_left_cx - half + (n_perimeters - 1) * line_width, detour_y),
        ],
    ))

    inner_offset = (n_perimeters - 1) * line_width
    right_inner_x1 = col_right_cx + half - inner_offset
    right_inner_y0 = cy - half + inner_offset
    lines.append("G10")
    lines.append(f"G1 Y{detour_y:.3f} F{int(speed_travel * 60)}")
    lines.append(f"G1 X{right_inner_x1:.3f} F{int(speed_travel * 60)}")
    lines.append(f"G1 Y{right_inner_y0:.3f} F{int(speed_travel * 60)}")
    lines.append("G11")

    lines.extend(draw_column(col_right_cx, is_first, skip_approach=True, seam_side="right"))

    if layer_num <= 2:
        for band_idx in range(n_bands):
            lines.extend(draw_tick_group(legend_centers[band_idx], band_idx + 1, is_first))

    lines.append("")

lines.append("")
lines.append("G1 Z150 F600")
lines.append("END_PRINT")

output_path = f"/tmp/calib_{args.material}_temp_tower.gcode"
with open(output_path, "w") as f:
    f.write("\n".join(lines) + "\n")

print(f"Generated {len(lines)} lines, {n_layers} layers, {n_bands} bands")
print(f"Band temps (bottom to top): {', '.join(f'{t}C' for t in band_temps)}")
print(f"Band height: {band_height}mm, total height: {total_height}mm")
print(f"Columns at X={col_left_cx:.1f} and X={col_right_cx:.1f}, Y={cy:.1f}, gap {column_gap}mm")
print(f"Mesh area: X={min_x}-{max_x}, Y={min_y}-{max_y}")
print(f"Output: {output_path}")
