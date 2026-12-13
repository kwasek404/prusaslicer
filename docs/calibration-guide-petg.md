# PETG Calibration Guide - Ender-3 / Klipper

PETG revival tracker for this printer. Based on [Ellis' Print Tuning Guide](https://ellis3dp.com/Print-Tuning-Guide/), same method as the ASA guide (`docs/calibration-guide-asa.md`).

**Printer**: Creality Ender-3, Klipper, Creality v4.2.7 board, CRTouch, dual-gear BMG extruder, bowden (~30cm), all-metal hotend, insulated enclosure, glass bed.

**Filament**: Fiberlogy PETG - nozzle 250C, bed 60C (first layer 70C), enclosure closed.

**Status**: Phase 2 (pressure advance) is complete, with a provisional value of 0.44 adopted from the 2026-12-12 tower and still awaiting validation on a real part. Phase 3 (retraction) is complete: 4.2 mm at 40/40 mm/s, measured 2026-12-13 from the retraction matrix. The remaining phases (temperature, extrusion multiplier, speed and fan, bridge) are pending, and their profile values are carried over from earlier profiles and provisional until the phase that measures them is complete.

---

## Purpose and Scope

The PETG profile went unusable and is being rebuilt from measured values instead of inherited ones. This document is the single source of truth for that work: current configuration, phase order, generator command per test, how to read each result, and what is deliberately excluded.

In scope - filament-specific calibration only:

- Temperature, pressure advance, retraction, extrusion multiplier, speed and cooling, bridges.

Out of scope - filament-agnostic motion calibration. Ringing, input shaper and acceleration limits are handled separately (see "Deliberately Out of Scope") because they do not depend on the polymer and must not block the PETG work.

Every value marked PROVISIONAL in the configuration tables is a starting point, not a result. Do not treat it as calibrated.

## Setup Assumptions

- **Enclosure closed** for every test. This is a health decision as well as a process one - the chamber runs as designed and PETG drafts do not enter the part.
- **Glass bed with glue stick** as release agent. PETG bonds to bare glass hard enough to pull chunks out of it. Never print PETG on bare glass.
- **Filament from a sealed vacuum bag.** No drying needed. If bubbling, popping or steam appears at the nozzle, dry the spool and re-run the phase that showed it.
- **Adaptive bed mesh.** The mesh is generated over the actual print area (10x10 grid scaled down per print), so each test gets a fresh local mesh. No saved mesh profile is relied on.

## Current PETG Configuration

### Filament Profile

`filament/Fiberlogy PETG @ENDER3.ini`

| Key | Value | Note |
|---|---|---|
| temperature | 250 | C |
| first_layer_temperature | 250 | C, same as rest |
| bed_temperature | 60 | C |
| first_layer_bed_temperature | 70 | C |
| min_fan_speed | 30 | percent - this is the value that reaches the G-code |
| max_fan_speed | 30 | percent, matches min |
| enable_dynamic_fan_speeds | 0 | disabled |
| bridge_fan_speed | 30 | percent |
| overhang_fan_speed_0 | 30 | percent, inactive while dynamic fan is off |
| overhang_fan_speed_1 | 30 | percent, inactive while dynamic fan is off |
| overhang_fan_speed_2 | 30 | percent, inactive while dynamic fan is off |
| overhang_fan_speed_3 | 30 | percent, inactive while dynamic fan is off |
| filament_max_volumetric_speed | 8 | mm3/s |
| cooling | 0 | PrusaSlicer auto-cooling off, fan comes from min_fan_speed |
| disable_fan_first_layers | 1 | no fan on layer 1 |
| start_filament_gcode | `SET_PRESSURE_ADVANCE ADVANCE=0.44` | measured 2026-12-12 from the PA tower, best band centred at Z=22 mm, still awaits validation on a real part with small features |
| start_filament_gcode | `SET_RETRACTION RETRACT_LENGTH=4.2 RETRACT_SPEED=40 UNRETRACT_SPEED=40` | measured 2026-12-13 from the retraction matrix, 4.2 mm at 40/40 mm/s |
| start_filament_gcode | `M221 S100` | extrusion multiplier 1.00, placeholder |

### Print Profile

`print/0.2 mm PETG (0.4 mm nozzle) @CREALITY.ini`

| Key | Value | Unit |
|---|---|---|
| layer_height | 0.2 | mm |
| first_layer_height | 0.2 | mm |
| perimeters | 3 | count |
| external_perimeter_speed | 40 | mm/s |
| perimeter_speed | 50 | mm/s |
| small_perimeter_speed | 40 | mm/s |
| infill_speed | 50 | mm/s |
| solid_infill_speed | 45 | mm/s |
| top_solid_infill_speed | 40 | mm/s |
| bridge_speed | 20 | mm/s |
| bridge_flow_ratio | 1 | ratio |
| travel_speed | 200 | mm/s |

### Motion Context

| Parameter | Value | Source |
|---|---|---|
| max_accel | 1000 | printer.cfg [printer] |
| square_corner_velocity | 5 | printer.cfg [printer] |
| input_shaper | DISABLED | printer.cfg [input_shaper] |

Every PETG measurement is taken with ringing uncompensated: input shaper is disabled and max_accel sits at 1000. Any value recorded here must be re-verified after the input shaper is enabled and acceleration is raised.

## Why the Old PETG Profile Was Unusable

The previous profile emitted a single `M106 S204` (80 percent fan) and held it for the entire print. On this part-cooling duct 80 percent is a layer-adhesion killer - the custom radial fan already blows too hard at 100 percent and breaks PLA layer adhesion. ASA runs 15 percent, which PrusaSlicer emits as `M106 S38.25`, and only holds layer adhesion at that level.

`max_fan_speed = 0` in that profile was inert. With `cooling = 0`, PrusaSlicer emits a constant fan from `min_fan_speed`, so the cap never reached the G-code and the 80 percent floor governed every layer.

Three more values in the old profile were never validated on the current hotend and duct: 260C nozzle, pressure advance 0.72, and 3.8mm retraction at 100 mm/s. They are treated as unknown, not as a baseline.

## Calibration Phases

Run the phases in order. Each one depends on the previous result:

1. Temperature - sets the thermal baseline everything else is measured at.
2. Pressure advance - needs correct temperature and drives retraction.
3. Retraction - stringing from bad retraction would corrupt the cooling test.
4. Extrusion multiplier - PA affects perceived flow, so EM follows PA.
5. Speed and fan - needs clean travel moves and a settled EM.
6. Bridges - last, at the chosen speed and fan.

All generators take the material set from `docs/calib_profiles.py` and print at PETG temperatures, fan, PA, EM and retraction from that file. Run each command from the repository root. Generated G-code lands in `/tmp/calib_petg_<test>.gcode`.

### Phase 1: Temperature Tower

```
python3 docs/gen_temp_tower.py --material petg
```

**Geometry**: one column pair, two 8x8mm columns with a 6mm gap, 30mm tall in three bands of 10mm. Band temperatures 255 / 250 / 245 C from bottom to top. 0.2mm layers, 40 mm/s perimeter. A tick legend is printed on layers 0-2 only, in front of the left column: one tick for band 1 (bottom, 255C), two ticks for band 2 (250C), three ticks for band 3 (245C).

**Reading**: stringing in the 6mm gap, band by band. Also check layer bonding (try to split the columns by hand) and surface finish on the walls. Choose the lowest band with no stringing and sound layer adhesion. Lower temperature means less ooze, so only go up if adhesion fails.

**Result**: pending.

### Phase 2: Pressure Advance

```
python3 docs/gen_pa_tower.py --material petg
```

**Geometry**: one 60x60mm tower, 50mm tall, 0.2mm layers, 45 mm/s perimeter speed, two perimeters. PA ramps linearly from 0.0 at the bottom to 1.0 at the top via `SET_PRESSURE_ADVANCE` per layer.

**Reading**: `PA = Z_mm x 0.0200`. Reference points for reading the tower:

| Height | PA at that height |
|---|---|
| Z=25 mm | 0.50 |
| Z=30 mm | 0.60 |
| Z=35 mm | 0.70 |

Look for corners that are sharp with no bulge before the corner and no gap or thin line after it. Too little PA leaves a bulge on the approach side, too much PA leaves a gap on the exit side.

**Result**: best band centred at about Z=22 mm, giving PA 0.44. The tower's visual resolution is roughly plus or minus 0.05. The value was cross-checked against the ASA reference scaled by speed, where 0.68 at 60 mm/s gives about 0.51 at 45 mm/s.

### Phase 3: Retraction

```
python3 docs/gen_retraction_test.py --material petg
```

**Geometry**: six column-pair towers in one print, each two 8x8mm columns 6mm apart. Retract speed 20 / 30 / 40 / 50 / 60 / 70 mm/s, one per tower. Retract length rises with height from 1.0mm at the bottom to 5.0mm at the top over 50mm of travel.

**Reading**: `retract_length = 1.0 + (Z / 50) * 4.0`, where Z is the height at which stringing in the gap disappears on a given tower. Note that height per tower, convert it with the formula, then pick a value toward the short end of the range with a retract speed the extruder can sustain without grinding - on this machine 40 mm/s, which is also the production perimeter speed.

**Result**: measured 2026-12-13. Six towers at 20 / 30 / 40 / 50 / 60 / 70 mm/s, 0.2 mm layers, 250 C, 30 percent fan. Clean gap height per tower and the converted length (`1.0 + (Z / 50) * 4.0`):

| Retract speed | Clean gap from | Converted retract length |
|---|---|---|
| 20 mm/s | 41 mm | 4.28 mm |
| 30 mm/s | 44 mm | 4.52 mm |
| 40 mm/s | 40 mm | 4.20 mm |
| 50 mm/s | 42 mm | 4.36 mm |
| 60 mm/s | 38 mm | 4.04 mm |
| 70 mm/s | 37 mm | 3.96 mm |

All six towers converge on 3.96-4.52 mm, so on this bowden setup the clean length barely depends on retract speed - the spread across the whole speed sweep is 0.56 mm.

**Adopted: 4.2 mm at 40/40 mm/s.** The 4.20 mm reading is the lower median of the six measurements, and it comes from the 40 mm/s tower, which is the production perimeter speed (`external_perimeter_speed` and `small_perimeter_speed` both run at 40 mm/s). The 70 mm/s tower does reach 3.96 mm, but that is only 6 percent shorter, and it costs double the retract speed - the wrong trade on a dual-gear extruder that already grinds PETG.

### Phase 4: Extrusion Multiplier

```
python3 docs/gen_em_test.py --material petg
```

**Geometry**: five 30x30x3mm cubes in one row, EM 0.90 / 0.93 / 0.96 / 0.99 / 1.02. Tick marks on the front face identify the cube: one tick for 0.90, five ticks for 1.02. `M221 S<pct>` switches flow per cube within each layer.

**Reading**: top surface quality and dimensional accuracy. Too low leaves gaps between top lines and a rough skin, too high piles material up and bulges the top. Measure wall thickness with calipers and compare against the sliced width. Then set `M221 S<pct>` in `start_filament_gcode` to the chosen value and keep PrusaSlicer's `extrusion_multiplier = 1` (Klipper-first principle).

**Result**: pending.

### Phase 5: Speed and Fan

```
python3 docs/gen_speed_fan_test.py --material petg
```

**Geometry**: four towers at 20 / 40 / 60 / 80 mm/s. Each tower has four faces overhanging at 0 / 20 / 35 / 50 degrees from vertical, so all four angles are present on every tower. Each tower also carries a pair of bridge pillars behind it. Fan is swept in 5mm bands from 100 percent at the bottom down to 0 percent at the top.

**Reading**: cleanest overhangs and bridges without cracking or delamination. PETG delaminates when over-cooled, so check layer bonding at each fan band by bending the part. Find the winning speed and height first, then read the fan band at that height - the band boundary gives the fan percentage to carry into the profile.

**Result**: pending.

### Phase 6: Bridge Matrix

```
python3 docs/gen_bridge_matrix_test.py --material petg
```

**Geometry**: a 5x5 matrix of cells, bridge speed 20 to 60 mm/s across columns and bridge flow ratio 0.7 to 1.1 across rows. Each cell is two 4x10mm towers with 25 parallel bridge lines spanning a 30mm air gap. The bridge layer sits at z=8.4mm. This generator switches the fan on at layer 2, the same as the other tests.

**Reading**: cohesive strands and minimal sag. A good bridge is a straight, continuous band of strands that does not droop or break into separate strings. Higher speed and higher flow both tend to make the strands sag. Apply the winning pair to `bridge_speed` and `bridge_flow_ratio` in the print profile.

**Result**: pending.

## Known Limitations of the Tooling

- **Layer height is material-aware in three generators.** `gen_pa_tower.py`, `gen_temp_tower.py` and `gen_retraction_test.py` consume the material's `test_layer` (0.2mm for PETG). `gen_em_test.py` and `gen_speed_fan_test.py` still print at 0.3mm layers, so their results are conservative relative to the 0.2mm production profile. A value that looks good at 0.3mm should be assumed good at 0.2mm, not re-derived.
- **Two more generators are material-parameterized but not speed-aware.** `gen_skew_test.py` and `gen_scv_accel_test.py` take the material set for temperature, fan, PA, EM and retraction, but print at a fixed 60 mm/s and 0.3mm layers. Their speed and layer are not tied to `test_speed` or `test_layer`.
- **No slicer metadata in generated G-code.** The files carry no PrusaSlicer metadata block, so Moonraker and Fluidd may display stale job metadata (filename, estimated time, filament use) from the previous print. The G-code itself is authoritative - read the comments at the top of the file, not the UI.

## Deliberately Out of Scope

Ringing and input shaper are handled in a separate track, in this order: mechanical gate (belts, rollers, gantry), ringing tower, input shaper frequencies, then max_accel.

Reason: motion calibration is filament-agnostic. It depends on mass, belts and frame stiffness, not on the polymer, so it must not block the PETG work. Running it later also does not invalidate the PETG results - PA, retraction and extrusion multiplier are flow properties, and raising acceleration afterwards leaves them intact. Verify them once the shaper is on (see Motion Context above), but do not wait for it.

## Run Log

One row per completed print. Do not prefill - a row exists only after the test has run and been read.

| Date | Test | Material Temperature Used | Result | Decision |
|---|---|---|---|---|
| 2026-12-12 | Pressure advance tower | 250 C | best corner band centred at Z=22 mm, PA=0.44 | adopted provisionally, awaiting real-part validation |
| 2026-12-13 | Retraction matrix | 250 C | clean gap from 37-44 mm depending on speed, 3.96-4.52 mm | adopted 4.2 mm at 40/40 |
