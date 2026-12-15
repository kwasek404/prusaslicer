# PETG Calibration Guide - Ender-3 / Klipper

PETG revival tracker for this printer. Based on [Ellis' Print Tuning Guide](https://ellis3dp.com/Print-Tuning-Guide/), same method as the ASA guide (`docs/calibration-guide-asa.md`).

**Printer**: Creality Ender-3, Klipper, Creality v4.2.7 board, CRTouch, dual-gear BMG extruder, bowden (~30cm), all-metal hotend, insulated enclosure, glass bed.

**Filament**: Fiberlogy PETG - nozzle 250C, bed 70C (first layer 85C), enclosure closed.

**Status**: Phases 2 (pressure advance), 3 (retraction) and 4 (extrusion multiplier) are complete. Pressure advance is 0.44, adopted from the 2026-12-12 tower and still awaiting validation on a real part. Retraction is 4.2 mm at 40/40 mm/s, measured 2026-12-13 from the retraction matrix. Extrusion multiplier is 1.03, measured 2026-12-13 from the EM test. Phase 5 (speed and fan) is partly read: fan is 20 percent, lowered from 40 on 2026-12-15 for hotend thermal margin after the 2026-12-14 verify_heater shutdown, and still awaits confirmation on a real part because the matrix was interrupted before the lowest fan bands were printed. Temperature is closed by decision on 2026-12-13 - 250 C is retained and the temperature tower will not be run, see Phase 1. Bridge is still pending, and its values are carried over from earlier profiles and provisional until that phase is complete.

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
| bed_temperature | 70 | C |
| first_layer_bed_temperature | 85 | C |
| min_fan_speed | 20 | percent - this is the value that reaches the G-code, lowered from 40 on 2026-12-15 to give the hotend thermal margin |
| max_fan_speed | 20 | percent, matches min |
| enable_dynamic_fan_speeds | 0 | disabled |
| bridge_fan_speed | 40 | absolute percent, independent of max_fan_speed. Acts as a floor that only raises the fan during bridges, so bridges run at 40 while walls run at 20, the bridge phase is still pending |
| overhang_fan_speed_0 | 40 | absolute percent, inactive while dynamic fan is off |
| overhang_fan_speed_1 | 40 | absolute percent, inactive while dynamic fan is off |
| overhang_fan_speed_2 | 40 | absolute percent, inactive while dynamic fan is off |
| overhang_fan_speed_3 | 40 | absolute percent, inactive while dynamic fan is off |
| filament_max_volumetric_speed | 8 | mm3/s |
| cooling | 0 | PrusaSlicer auto-cooling off, fan comes from min_fan_speed |
| disable_fan_first_layers | 1 | no fan on layer 1 |
| start_filament_gcode | `SET_PRESSURE_ADVANCE ADVANCE=0.44` | measured 2026-12-12 from the PA tower, best band centred at Z=22 mm, still awaits validation on a real part with small features |
| start_filament_gcode | `SET_RETRACTION RETRACT_LENGTH=4.2 RETRACT_SPEED=40 UNRETRACT_SPEED=40` | measured 2026-12-13 from the retraction matrix, 4.2 mm at 40/40 mm/s |
| start_filament_gcode | `M221 S103` | extrusion multiplier 1.03, measured 2026-12-13 from the EM test |

Bed targets were raised on 2026-12-13, from 70/60 to 85 first layer and 70 steady, after a print detached at Z 15 mm. The 15 C step between the first layer and the rest is kept on purpose, a larger drop at layer 2 would contract the part harder.

Fan was raised from 30 to 40 percent on 2026-12-13, from the speed/fan matrix on the 80 mm/s tower. The matrix was interrupted by the part detaching before the lowest fan bands were printed, so the value covers what was reached and still awaits confirmation on a real part at production settings. It was lowered to 20 percent on 2026-12-15 for hotend thermal margin: in the 2026-12-14 production print the heater ran a mean duty of about 0.92 at 250 C with a 40 percent fan, with the 95th percentile at 1.000, and verify_heater shut the printer down at 242.3 C. The earlier 2026-12-12 shutdown came from a folded silicone sock, not from the fan. A fragment of the 20 percent band printed before the part detached, and the operator read it as acceptable quality, but the band was not completed and the 10 and 0 percent bands were never reached, so the value still awaits validation on a real part.

### Print Profile

`print/0.2 mm PETG (0.4 mm nozzle) @CREALITY.ini`

| Key | Value | Unit |
|---|---|---|
| layer_height | 0.2 | mm |
| first_layer_height | 0.2 | mm |
| perimeters | 5 | count |
| external_perimeter_speed | 40 | mm/s |
| perimeter_speed | 40 | mm/s |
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
| input_shaper | ACTIVE (mzv) | printer.cfg [input_shaper], see `docs/calibration-guide-asa.md` section 4.4 |

Every PETG result recorded here before 2026-12-14 was taken with ringing uncompensated, input shaper disabled and max_accel at 1000. The shaper is now active and material-independent - it compensates frame resonance, not the polymer - so it leaves those flow values unchanged. Its measurement and applied frequencies are documented once, machine-level, in `docs/calibration-guide-asa.md` section 4.4, and are not repeated here. Re-verify the values on a real part only if max_accel is raised later.

## Why the Old PETG Profile Was Unusable

The previous profile emitted a single `M106 S204` (80 percent fan) and held it for the entire print. On this part-cooling duct 80 percent is a layer-adhesion killer - the custom radial fan already blows too hard at 100 percent and breaks PLA layer adhesion. ASA runs 15 percent, which PrusaSlicer emits as `M106 S38.25`, and only holds layer adhesion at that level.

`max_fan_speed = 0` in that profile was inert. With `cooling = 0`, PrusaSlicer emits a constant fan from `min_fan_speed` on ordinary moves, so the cap never reached the G-code and the 80 percent floor governed every layer. Bridges are the one exception: `bridge_fan_speed` is read and applied independently of `cooling`, as a raise-only floor (`src/libslic3r/GCode/CoolingBuffer.cpp`, PrusaSlicer 2.9.6, verified in source), which is why that key still matters in the current profile.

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

**Result**: not run, closed by decision on 2026-12-13. The nozzle temperature stays at a constant 250 C and this phase will not be run. The operator's reasoning comes from long experience with this specific hotend: below 250 C the layer bonding degrades, and above 250 C the nozzle clogs. On this machine 250 C is therefore the only workable point, not the middle of an unmeasured range.

The trade-off is stated rather than hidden: the temperature axis is not characterized. Stringing, layer bonding and surface finish are read at 250 C only, and the pressure advance, retraction, extrusion multiplier and fan values recorded in later phases are all tied to that temperature. Every phase measured so far, 2 through 5, ran at 250 C, so the fixed baseline does not invalidate those results. It does mean that none of them has a second temperature to compare against, and that the 250 C layer bonding behavior rests on the operator's long experience with this hotend rather than on a printed ladder.

This is a deliberate engineering choice, not an oversight, and it is reversible. A part that shows a temperature symptom - poor layer bonding, unexpected oozing, a clog - is the trigger to reopen it. The tower is still available for that case (`python3 docs/gen_temp_tower.py --material petg`), and the geometry and reading notes above apply unchanged, read from 255 / 250 / 245 C as designed.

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

**Geometry**: five 30x30x3mm cubes in one row, EM 0.94 / 0.97 / 1.00 / 1.03 / 1.06, centered on 1.00, which was the profile value when the test ran. Tick marks on the front face identify the cube: one tick for 0.94, five ticks for 1.06. `M221 S<pct>` switches flow per cube within each layer.

**Reading**: top surface quality and dimensional accuracy. Too low leaves gaps between top lines and a rough skin, too high piles material up and bulges the top. Measure wall thickness with calipers and compare against the sliced width. Then set `M221 S<pct>` in `start_filament_gcode` to the chosen value and keep PrusaSlicer's `extrusion_multiplier = 1` (Klipper-first principle).

**Result**: measured 2026-12-13. Five cubes at `M221 S94` / `S97` / `S100` / `S103` / `S106`, that is EM 0.94 / 0.97 / 1.00 / 1.03 / 1.06, printed at 0.3 mm layers, 250 C, 30 percent fan. The sweep is centered on 1.00.

| Cube | `M221` | Reading |
|---|---|---|
| 1 | S94 | not reported by the operator |
| 2 | S97 | not reported by the operator |
| 3 | S100 | gaps in the fusing |
| 4 | S103 | ideal, well fused, no over-extrusion |
| 5 | S106 | slight over-extrusion |

S103 is the lowest multiplier that produces a well-fused surface without over-extrusion, so it is the adopted value. S100 still shows gaps in the fusing, and S106 has already gone past the point where material starts to pile up, which puts the usable window in a narrow band around 1.03.

That the nominal 1.00 under-extrudes by 3 percent is consistent with a slightly undersized filament diameter. The profile carries `filament_diameter = 1.75`, and a spool that averages a little below that nominal figure shows exactly this symptom: flow has to be raised to reach the same bead width. Before blaming the profile further, measure the filament in several places with calipers.

**Caveat**: the test ran at 0.3 mm layers, which at the test geometry is about 5.4 mm3/s, while production runs 0.2 mm layers, about 3.6 mm3/s. Lower volumetric flow needs marginally less push per unit length, so the value must be confirmed on a real part at production settings before it is treated as settled.

### Phase 5: Speed and Fan

```
python3 docs/gen_speed_fan_test.py --material petg
```

> **Both materials sweep the fan DESCENDING, 100 percent at the bottom and 0 at the top.** PETG previously ran an ascending sweep out of concern that 100 percent fan at 250 C would exceed the heater. That concern was wrong. The fault behind the 2026-12-12 `verify_heater` shutdown was a folded silicone sock, and after reseating it the hotend was verified to hold 250 C with the part fan at 100 percent and no extrusion. The PETG order is therefore restored to the ASA design. The fan bands live in `docs/calib_profiles.py` under the `petg` entry, and the emitted G-code header states the actual order and direction - always read it before interpreting the part.

**Geometry**: four towers at 20 / 40 / 60 / 80 mm/s. Each tower has four faces overhanging at 0 / 20 / 35 / 50 degrees from vertical, so all four angles are present on every tower. Each tower also carries a pair of bridge pillars behind it. Fan is swept in 5mm bands from 100 percent at the bottom DOWN to 0 percent at the top: 100 / 80 / 60 / 40 / 20 / 10 / 0.

**Reading**: the fan starts at 100 percent and drops one band every 5 mm, so the bottom bands test adhesion under maximum cooling while the top bands carry the aggressive overhang faces with the least cooling. PETG delaminates when over-cooled, so watch the 100 and 80 percent bands for lifting or layer separation, and check layer bonding at each band by bending the part. Full fan at the bottom is an accepted adhesion risk, and if the part detaches there, record the height but do not read it as a verdict on the fan. These towers grow outward and make a poor adhesion test, see Known Limitations. Find the winning speed and height first, then read the fan band at that height - the band boundary gives the fan percentage to carry into the profile.

**Heater duty**: no shutdown is expected. The 2026-12-12 `verify_heater` trip that motivated the ascending design came from a folded silicone sock, not from heater capacity, and the hotend held 250 C at 100 percent fan with no extrusion once the sock was reseated. High volumetric flow combined with high fan can still saturate the heater, so watch the duty in the first minutes rather than assuming a trip. If it does trip, record the height, that is a real ceiling. A second shutdown on 2026-12-14 carried the same signature at 250 C with a 40 percent fan and a correctly seated sock, so the sock does not explain that one and the no-shutdown expectation above no longer holds at 40 percent.

**Result**: measured 2026-12-13. The matrix is four towers at 20 / 40 / 60 / 80 mm/s, each with four overhang faces at 0 / 20 / 35 / 50 degrees from vertical and a pair of bridge pillars behind it, and the fan drops one band every 5 mm: 100 / 80 / 60 / 40 / 20 / 10 / 0 percent.

The operator read the 40 percent band as perfect overhang quality on tower 4, the 80 mm/s tower, which is the hardest case in the matrix: the 50 degree face comes out clean at the fastest speed under moderate cooling. The 100, 80 and 60 percent bands were printed before it but are not part of the reported reading, so they are not recorded here. The print was interrupted by the part detaching from the bed, so the reading covers the bands reached, up to and including a fragment of the 20 percent band, and the 10 and 0 percent bands at the top were never printed.

**Adopted: 40 percent fan**, applied to `min_fan_speed`, `max_fan_speed`, `bridge_fan_speed` and the four `overhang_fan_speed` keys in the filament profile, and to `fan_pct` in `docs/calib_profiles.py`. Superseded on 2026-12-15: min_fan_speed, max_fan_speed and fan_pct were lowered to 20 percent for hotend thermal margin, and bridge_fan_speed plus the four overhang_fan_speed keys were deliberately left at 40.

**Caveat**: the value was read on this test part only. It carries a 20x20 mm base with overhangs growing outward to 35 mm of height, so it is not a production part and the value must be confirmed on a real part at production settings before it is treated as settled. The detachment during the run is not evidence about the fan setting, see Known Limitations.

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
- **The speed/fan matrix towers grow outward, so the test part is top-heavy.** The towers start from a 20x20 mm base and widen with every layer as the 20, 35 and 50 degree faces overhang outward, up to 35 mm of height. That geometry is unsuitable for judging bed adhesion: the footprint stays small while the mass and the leverage above it grow, so a detachment during this test says nothing about adhesion on a production part. Read the matrix for overhang quality and layer bonding only, and never carry a bed-adhesion conclusion out of it.

## Deliberately Out of Scope

Ringing and input shaper are handled in a separate track, in this order: mechanical gate (belts, rollers, gantry), ringing tower, input shaper frequencies, then max_accel.

Reason: motion calibration is filament-agnostic. It depends on mass, belts and frame stiffness, not on the polymer, so it must not block the PETG work. Running it later also does not invalidate the PETG results - PA, retraction and extrusion multiplier are flow properties, and raising acceleration afterwards leaves them intact. Verify them once the shaper is on (see Motion Context above), but do not wait for it.

## Run Log

One row per completed print. Do not prefill - a row exists only after the test has run and been read. A phase closed by decision instead of by a print also gets a row, and the Result column then states plainly that no print ran.

| Date | Test | Material Temperature Used | Result | Decision |
|---|---|---|---|---|
| 2026-12-12 | Pressure advance tower | 250 C | best corner band centred at Z=22 mm, PA=0.44 | adopted provisionally, awaiting real-part validation |
| 2026-12-13 | Retraction matrix | 250 C | clean gap from 37-44 mm depending on speed, 3.96-4.52 mm | adopted 4.2 mm at 40/40 |
| 2026-12-13 | Extrusion multiplier | 250 C | S100 gaps, S103 ideal, S106 slight over-extrusion | adopted S103 |
| 2026-12-13 | Speed and fan | 250 C | part detached after 49 layers at Z 15 mm | raised bed to 85/70 |
| 2026-12-13 | Speed and fan, second attempt | 250 C | 40 percent fan gives clean 50 degree overhangs on the 80 mm/s tower, the hardest case. Print interrupted by the part detaching after the 20 percent band began, before the 10 and 0 percent bands were reached | adopted 40 percent fan, pending confirmation on a real part |
| 2026-12-13 | Temperature tower | 250 C | 250 C retained by decision, tower not run | 250 C kept, phase closed, reversible if a part shows a temperature symptom |
| 2026-12-14 | Production print, connector, PETG | 250 C | `verify_heater` shutdown at 242.3 C after 2 h 52 min at Z 6.4 mm, mean heater duty 0.92 with p95 at 1.000 at 40 percent fan | fan lowered to 20 percent for hotend thermal margin, no print ran to validate the new value |
